# AIDEN Control Android source snapshot

This is the generated, allow-listed source snapshot for package `local.aiden.aiden_control`.
The canonical generator is `hands/apk_templates.py` + `hands/apk_builder.py`; do not hand-edit generated Java as the builder verifies its exact output.

Build from Termux:

```sh
PYTHONPATH="$HOME/AIDEN_FINAL_BUILD" python -m hands.apk_builder build aiden_control
```

The WebView loads the WOV UI at `http://127.0.0.1:8000/ui`. UI source is `servers/wov/webui/index.html`. The native shell restores WebView state, supports Back navigation, blocks file/content access, and shows a retry page if the local WOV endpoint is unavailable.


Native shell behavior: preserves/restores WebView state across Activity recreation, supports Back navigation inside the WebView, disables file/content access, and loads only the fixed local WOV URL. It does not start the Termux services.
