"""Conservative observation grouping; does not invent a fused measurement."""
def group_by_modality(observations):
    grouped = {}
    for obs in observations:
        item = obs.to_dict() if hasattr(obs, 'to_dict') else dict(obs)
        grouped.setdefault(item.get('modality', 'unknown'), []).append(item)
    return grouped

def fusion_report(observations):
    grouped = group_by_modality(observations)
    return {'fusion_status': 'grouped_only',
            'note': 'Different physical modalities are not numerically merged without a validated model.',
            'modalities': grouped}
