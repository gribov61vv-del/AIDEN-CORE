package local.aiden.aiden_sensors;

import android.app.Activity;
import android.os.Bundle;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class MainActivity extends Activity implements SensorEventListener {
    private static final int PORT = 8765;
    private SensorManager sensorManager;
    private final Map<Integer, JSONObject> latest = new HashMap<>();
    private final Map<Integer, Sensor> catalog = new HashMap<>();
    private volatile boolean sampling = false;
    private volatile boolean serverRunning = false;
    private ServerSocket serverSocket;
    private Thread serverThread;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        TextView screen = new TextView(this);
        screen.setTextSize(16);
        screen.setPadding(28, 36, 28, 36);
        setContentView(screen);
        sensorManager = (SensorManager) getSystemService(SENSOR_SERVICE);
        List<Sensor> sensors = sensorManager.getSensorList(Sensor.TYPE_ALL);
        StringBuilder summary = new StringBuilder();
        summary.append("AIDEN SENSOR COMPANION 1.0\n\n");
        summary.append("Локальный мост: http://127.0.0.1:").append(PORT).append("/sensors\n");
        summary.append("Доступные датчики: ").append(sensors.size()).append("\n\n");
        for (Sensor sensor : sensors) {
            catalog.put(sensor.getType(), sensor);
            summary.append(sensor.getName()).append("\n  type=").append(sensor.getType())
                   .append(" | vendor=").append(sensor.getVendor()).append("\n");
        }
        if (sensors.isEmpty()) summary.append("Android не сообщил доступных датчиков.");
        screen.setText(summary.toString());
        startHttpBridge();
    }

    @Override protected void onResume() {
        super.onResume();
        if (sensorManager != null) {
            for (Sensor sensor : catalog.values())
                sensorManager.registerListener(this, sensor, SensorManager.SENSOR_DELAY_UI);
            sampling = true;
        }
    }

    @Override protected void onPause() {
        sampling = false;
        if (sensorManager != null) sensorManager.unregisterListener(this);
        super.onPause();
    }

    @Override protected void onDestroy() {
        stopHttpBridge();
        super.onDestroy();
    }

    @Override public void onSensorChanged(SensorEvent event) {
        try {
            JSONObject item = new JSONObject();
            item.put("name", event.sensor.getName());
            item.put("type", event.sensor.getType());
            item.put("vendor", event.sensor.getVendor());
            JSONArray values = new JSONArray();
            for (float value : event.values) values.put((double) value);
            item.put("values", values);
            item.put("accuracy", event.accuracy);
            item.put("timestamp_ns", event.timestamp);
            synchronized (latest) { latest.put(event.sensor.getType(), item); }
        } catch (Exception ignored) { }
    }

    @Override public void onAccuracyChanged(Sensor sensor, int accuracy) { }

    private JSONObject snapshot() {
        JSONObject root = new JSONObject();
        try {
            root.put("service", "AIDEN Sensor Companion");
            root.put("version", "1.0.0");
            root.put("running", serverRunning);
            root.put("sampling", sampling);
            root.put("timestamp_ms", System.currentTimeMillis());
            JSONArray available = new JSONArray();
            for (Sensor sensor : catalog.values()) {
                JSONObject item = new JSONObject();
                item.put("name", sensor.getName());
                item.put("type", sensor.getType());
                item.put("vendor", sensor.getVendor());
                item.put("maximum_range", sensor.getMaximumRange());
                item.put("resolution", sensor.getResolution());
                item.put("power_ma", sensor.getPower());
                available.put(item);
            }
            root.put("available_sensors", available);
            JSONArray readings = new JSONArray();
            synchronized (latest) {
                for (JSONObject value : latest.values()) readings.put(value);
            }
            root.put("readings", readings);
        } catch (Exception ignored) { }
        return root;
    }

    private void startHttpBridge() {
        serverThread = new Thread(() -> {
            try {
                serverSocket = new ServerSocket(PORT, 8, InetAddress.getByName("127.0.0.1"));
                serverRunning = true;
                while (serverRunning) {
                    Socket client = serverSocket.accept();
                    client.setSoTimeout(2500);
                    try {
                        BufferedReader in = new BufferedReader(new InputStreamReader(
                                client.getInputStream(), StandardCharsets.US_ASCII));
                        String request = in.readLine();
                        String path = "/";
                        if (request != null) {
                            String[] parts = request.split(" ");
                            if (parts.length > 1) path = parts[1];
                        }
                        while (true) {
                            String header = in.readLine();
                            if (header == null || header.length() == 0) break;
                        }
                        if (path.equals("/sensors") || path.equals("/status"))
                            sendJson(client, 200, snapshot().toString());
                        else sendJson(client, 404, "{\"error\":\"not_found\"}");
                    } catch (Exception ignored) {
                    } finally {
                        try { client.close(); } catch (Exception ignored) { }
                    }
                }
            } catch (Exception ignored) {
            } finally {
                serverRunning = false;
                try { if (serverSocket != null) serverSocket.close(); } catch (Exception ignored) { }
            }
        }, "AIDEN-Sensor-HTTP");
        serverThread.setDaemon(true);
        serverThread.start();
    }

    private void sendJson(Socket socket, int code, String body) throws Exception {
        byte[] data = body.getBytes(StandardCharsets.UTF_8);
        String status = code == 200 ? "200 OK" : "404 Not Found";
        String headers = "HTTP/1.1 " + status + "\r\n" +
                "Content-Type: application/json; charset=utf-8\r\n" +
                "Content-Length: " + data.length + "\r\n" +
                "Connection: close\r\n\r\n";
        OutputStream out = socket.getOutputStream();
        out.write(headers.getBytes(StandardCharsets.US_ASCII));
        out.write(data);
        out.flush();
    }

    private void stopHttpBridge() {
        serverRunning = false;
        try { if (serverSocket != null) serverSocket.close(); } catch (Exception ignored) { }
        if (serverThread != null) serverThread.interrupt();
    }
}