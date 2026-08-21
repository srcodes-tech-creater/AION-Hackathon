from flask import Flask, render_template, request, jsonify, send_file
import os, json, io, csv
from datetime import datetime, timezone
from analyzer import analyze_profile

app = Flask(__name__)
ANALYSIS_HISTORY = []

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/analyze', methods=['POST'])
def api_analyze():
    data = request.get_json(force=True) or {}
    profile_url = data.get('profile_url', '').strip()
    if not profile_url:
        return jsonify({'error': 'profile_url is required'}), 400
    raw = {
        'profile_url': profile_url,
        'username': data.get('username', '').strip(),
        'bio': data.get('bio', '').strip(),
        'category_hint': data.get('category_hint', '').strip(),
        'captions': [c.strip() for c in data.get('captions', []) if c and c.strip()],
        'contact_visible': data.get('contact_visible', '').strip(),
        'followers': data.get('followers'),
        'following': data.get('following'),
        'posts_count': data.get('posts_count'),
        'avg_likes': data.get('avg_likes'),
        'avg_comments': data.get('avg_comments'),
        'avg_views': data.get('avg_views'),
        'posts_per_week': data.get('posts_per_week'),
        'recent_growth_percent': data.get('recent_growth_percent'),
    }
    try:
        result = analyze_profile(raw)
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400
    result['analyzed_at'] = datetime.now(timezone.utc).isoformat()
    ANALYSIS_HISTORY.append(result)
    if len(ANALYSIS_HISTORY) > 50:
        ANALYSIS_HISTORY.pop(0)
    return jsonify(result)

@app.route('/api/history')
def api_history():
    return jsonify(ANALYSIS_HISTORY[::-1])

@app.route('/api/export/<fmt>', methods=['POST'])
def api_export(fmt):
    result = request.get_json(force=True) or {}
    if fmt == 'json':
        buf = io.BytesIO(json.dumps(result, indent=2, ensure_ascii=False).encode('utf-8'))
        buf.seek(0)
        return send_file(buf, mimetype='application/json', as_attachment=True, download_name='instaintel_analysis.json')
    if fmt == 'csv':
        buf = io.StringIO()
        flat = flatten_result(result)
        writer = csv.writer(buf)
        writer.writerow(flat.keys())
        writer.writerow(flat.values())
        mem = io.BytesIO(buf.getvalue().encode('utf-8'))
        mem.seek(0)
        return send_file(mem, mimetype='text/csv', as_attachment=True, download_name='instaintel_analysis.csv')
    return jsonify({'error': 'unsupported format'}), 400

def flatten_result(r):
    metrics = r.get('metrics', {})
    cls = r.get('classification', {})
    lead = r.get('lead', {})
    return {
        'username': r.get('username',''), 'profile_url': r.get('profile_url',''),
        'business_category': cls.get('primary_category',''), 'sub_category': cls.get('sub_category',''),
        'segment': cls.get('segment',''), 'followers': metrics.get('followers',''),
        'following': metrics.get('following',''), 'posts_count': metrics.get('posts_count',''),
        'avg_likes': metrics.get('avg_likes',''), 'avg_comments': metrics.get('avg_comments',''),
        'avg_views': metrics.get('avg_views',''), 'engagement_rate_percent': metrics.get('engagement_rate_percent',''),
        'activity_score': metrics.get('activity_score',''), 'growth_percent': metrics.get('recent_growth_percent',''),
        'lead_score': lead.get('score',''), 'lead_interest': lead.get('interest_level',''),
        'recommended_action': lead.get('recommended_action',''), 'contact': r.get('contact',''),
        'services': '; '.join(r.get('services',[])), 'content_themes': '; '.join(r.get('content_themes',[])),
        'audience': r.get('target_audience',''), 'summary': r.get('ai_summary','') if isinstance(r.get('ai_summary'),str) else json.dumps(r.get('ai_summary',''), ensure_ascii=False)
    }

@app.route('/api/graph-fetch', methods=['POST'])
def api_graph_fetch():
    return jsonify({'error':'not_configured','message':'Official Instagram Graph API mode requires a Meta app, Instagram Business Login, permissions and an authorised business/creator account. Manual analysis remains available for the demo.'}), 501

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=int(os.environ.get('PORT', 2134)))
