"""Read-only preparation for review. A reference is never a rights or clinical decision."""
from collections import Counter
from .models import Activity


def latest_candidates():
    """Stream latest non-demo rows without holding complete activity content in memory."""
    previous = None
    candidates = (Activity.objects.filter(is_demo=False)
                  .select_related('variety')
                  .only('series', 'version', 'variety__code', 'state', 'audio_a', 'audio_b', 'image_a', 'image_b')
                  .order_by('series', '-version', '-pk'))
    for activity in candidates.iterator(chunk_size=250):
        if activity.series != previous:
            yield activity
            previous = activity.series


def missing_slots(activity, kind):
    return [side.upper() for side in ('a', 'b') if not getattr(activity, kind+'_'+side).strip()]


def pipeline_counts(offered):
    counts = {code: Counter() for code in offered}
    for activity in latest_candidates():
        by_code = counts.get(activity.variety.code)
        if by_code is None:
            continue
        by_code['latest_versions'] += 1
        by_code[activity.state] += 1
        if missing_slots(activity, 'audio'):
            by_code['missing_one_or_more_audio_references'] += 1
    keys = ('latest_versions', 'draft', 'review', 'approved', 'published',
            'withdrawn', 'missing_one_or_more_audio_references')
    return {code:{key:values[key] for key in keys} for code,values in counts.items()}


def review_queue(offered):
    rows = []
    for activity in latest_candidates():
        code = activity.variety.code
        if code not in offered:
            continue
        rows.append({
            'variety': code, 'series': str(activity.series), 'version': activity.version,
            'state': activity.state, 'missing_audio': missing_slots(activity,'audio'),
            'missing_image': missing_slots(activity,'image'),
        })
    return {
        'schema': 'nehedrou-editorial-worklist-v1',
        'scope': 'Latest non-demo references in offered varieties. No media, rights, review or clinical assurance.',
        'by_variety': {code:{
            'series': sum(r['variety']==code for r in rows),
            'missing_audio_slots': sum(len(r['missing_audio']) for r in rows if r['variety']==code),
            'missing_image_slots': sum(len(r['missing_image']) for r in rows if r['variety']==code),
        } for code in offered},
        'rows': sorted(rows,key=lambda r:(r['variety'],r['series'])),
    }
