import os, re, json, math

USE_LLM = bool(os.environ.get('ANTHROPIC_API_KEY') or os.environ.get('OPENAI_API_KEY'))

CATEGORY_KEYWORDS = {
    'Food & Beverage':['cafe','restaurant','bakery','food','catering','kitchen','menu','chef','bistro','cake','bakes'],
    'Fashion & Apparel':['boutique','clothing','apparel','fashion','wear','tailor','outfit','collection','dress'],
    'Beauty & Wellness':['salon','spa','makeup','skincare','wellness','beauty','hair','nails','cosmetic'],
    'Marketing & Digital Agency':['marketing','agency','branding','seo','ads','social media management','growth'],
    'SaaS / Tech':['software','saas','app','platform','tech','automation','api','startup','ai','data'],
    'Fitness & Sports':['gym','fitness','yoga','training','coach','workout','sports','nutrition'],
    'Education & Coaching':['academy','coaching','classes','tutor','course','training institute','learning','education'],
    'Real Estate':['real estate','property','realty','apartments','builders','interiors'],
    'Creator / Freelancer':['freelancer','artist','photographer','designer','content creator','influencer'],
    'Retail / E-commerce':['shop','store','ecommerce','e-commerce','online store','products'],
}
SERVICE_PATTERNS=[r'\border now\b',r'\bdm to order\b',r'\bbook (?:a|an|now)\b',r'\bfree delivery\b',r'\bhome delivery\b',r'\bappointments?\b',r'\bconsultation\b',r'\bcustom(?:ised|ized)? orders?\b',r'\bcontact us\b']
AUDIENCE_HINTS={
    'young adults / Gen Z':['trendy','aesthetic','vibe','college','campus','y2k'],
    'working professionals':['corporate','office','professional','b2b','enterprise'],
    'families / parents':['family','kids','home','household'],
    'local / hyperlocal customers':['near me','location','walk-in','visit us','chennai','delhi','mumbai','bangalore'],
    'small business owners':['small business','entrepreneurs','startups','smb']}
B2B_MARKERS=['agency','saas','software','b2b','consulting','enterprise','platform','solutions']
B2C_MARKERS=['freelancer','creator','boutique','salon','cafe','shop','influencer','bakery','restaurant']

def num(v):
    if v in (None,'','null'): return None
    try: return float(str(v).replace(',','').strip())
    except: return None

def _text_pool(raw):
    return ' '.join([raw.get('bio',''),raw.get('category_hint',''),*raw.get('captions',[])]).lower()

def classify_category(text):
    scores={cat:sum(1 for kw in kws if kw in text) for cat,kws in CATEGORY_KEYWORDS.items()}
    scores={k:v for k,v in scores.items() if v}
    if not scores: return 'Uncategorised / General Business','General'
    primary=max(scores,key=scores.get)
    return primary, primary

def extract_services(text,captions):
    pool=' '.join(captions).lower()+' '+text
    found=[]
    for pattern in SERVICE_PATTERNS:
        for m in re.finditer(pattern,pool):
            s=m.group(0).strip()
            if s and s not in found: found.append(s[:80])
    return found[:8]

def extract_content_themes(captions):
    joined=' '.join(captions).lower(); themes=[]
    theme_kw={
        'product showcase':['new arrival','launch','collection','product','new product'],
        'promotions/offers':['sale','offer','discount','% off','deal'],
        'behind the scenes':['bts','behind the scenes','process','team'],
        'customer testimonials':['testimonial','review','happy customer','thank you'],
        'educational/tips':['tip','how to','did you know','guide','tutorial'],
        'engagement/community':['giveaway','tag a friend','comment below','follow us'],}
    for theme,kws in theme_kw.items():
        if any(k in joined for k in kws): themes.append(theme)
    return themes or (['general brand content'] if captions else [])

def infer_audience(text):
    hits=[a for a,kws in AUDIENCE_HINTS.items() if any(k in text for k in kws)]
    return ', '.join(hits) if hits else 'general local consumer audience'

def infer_segment(text):
    b=sum(1 for k in B2B_MARKERS if k in text); c=sum(1 for k in B2C_MARKERS if k in text)
    return 'B2B' if b>c else 'B2C' if c>b else 'Mixed / Unclear'

def extract_contact(raw):
    text=raw.get('bio','')+' '+raw.get('contact_visible','')
    email=re.search(r'[\w.\-+]+@[\w.\-]+\.\w+',text)
    phone=re.search(r'(?:\+?\d[\d\s()\-]{8,}\d)',text)
    out=[]
    if email: out.append('email: '+email.group(0))
    if phone: out.append('phone: '+re.sub(r'\s+',' ',phone.group(0)).strip())
    return '; '.join(out) if out else 'not detected — check bio link / contact button'

def calculate_metrics(raw):
    followers=num(raw.get('followers')); following=num(raw.get('following')); posts=num(raw.get('posts_count'))
    likes=num(raw.get('avg_likes')); comments=num(raw.get('avg_comments')); views=num(raw.get('avg_views'))
    ppw=num(raw.get('posts_per_week')); growth=num(raw.get('recent_growth_percent'))
    engagement=None
    if followers and followers>0 and (likes is not None or comments is not None):
        engagement=((likes or 0)+(comments or 0))/followers*100
    view_rate=(views/followers*100) if followers and views is not None else None
    activity=round(min(100,(ppw or 0)*12),1) if ppw is not None else None
    if activity is None and posts is not None: activity=round(min(100,posts/100*100),1)
    health=50
    if engagement is not None: health += min(25, engagement*5)
    if activity is not None: health += min(15, activity*.15)
    if growth is not None: health += max(-10,min(10,growth))
    return {
        'followers':int(followers) if followers is not None and followers.is_integer() else followers,
        'following':int(following) if following is not None and following.is_integer() else following,
        'posts_count':int(posts) if posts is not None and posts.is_integer() else posts,
        'avg_likes':int(likes) if likes is not None and likes.is_integer() else likes,
        'avg_comments':int(comments) if comments is not None and comments.is_integer() else comments,
        'avg_views':int(views) if views is not None and views.is_integer() else views,
        'posts_per_week':ppw,'recent_growth_percent':growth,
        'engagement_rate_percent':round(engagement,2) if engagement is not None else None,
        'view_rate_percent':round(view_rate,2) if view_rate is not None else None,
        'activity_score':activity,
        'account_health_score':round(min(100,max(0,health)),1) if any(x is not None for x in [engagement,activity,growth]) else None,
        'calculation_note':'Engagement rate = (average likes + average comments) / followers × 100. Metrics are calculated only from values supplied/officially obtained; missing values are not invented.'
    }

def score_lead(category,segment,services,themes,metrics):
    score=30
    if category!='Uncategorised / General Business': score+=15
    if services: score+=10
    if themes: score+=10
    if segment in ('B2B','B2C'): score+=5
    er=metrics.get('engagement_rate_percent')
    if er is not None:
        score += 15 if er>=5 else 10 if er>=2 else 5
    if metrics.get('activity_score') is not None: score += 5 if metrics['activity_score']>=60 else 2
    if metrics.get('recent_growth_percent') is not None and metrics['recent_growth_percent']>0: score += 5
    score=min(100,round(score))
    if score>=80: level='High'; action='Prioritise outreach — strong business and activity signals.'
    elif score>=60: level='Medium'; action='Add to nurture — collect more verified profile metrics.'
    else: level='Low'; action='Insufficient signal — gather more profile and post data.'
    return score,level,action

def build_summary(category,segment,metrics,themes,audience):
    parts=[f'This profile is classified as {category} ({segment}).']
    er=metrics.get('engagement_rate_percent')
    if er is not None: parts.append(f'Its calculated average engagement rate is {er:.2f}% based on the supplied follower, like and comment values.')
    if metrics.get('recent_growth_percent') is not None: parts.append(f'Reported recent growth is {metrics["recent_growth_percent"]:.1f}%.')
    if themes: parts.append('Content signals include '+', '.join(themes[:3])+'.')
    parts.append(f'Likely audience: {audience}.')
    return ' '.join(parts)

def analyze_profile(raw):
    text=_text_pool(raw); category,sub=classify_category(text)
    services=extract_services(text,raw.get('captions',[])); themes=extract_content_themes(raw.get('captions',[]))
    audience=infer_audience(text); segment=infer_segment(text); contact=extract_contact(raw)
    metrics=calculate_metrics(raw); score,interest,action=score_lead(category,segment,services,themes,metrics)
    result={'username':raw.get('username') or _guess_username(raw.get('profile_url','')),'profile_url':raw.get('profile_url',''),
      'classification':{'primary_category':category,'sub_category':sub,'segment':segment},'metrics':metrics,
      'services':services or ['No explicit services detected — add captions for better results'],'content_themes':themes,
      'target_audience':audience,'contact':contact,'lead':{'score':score,'interest_level':interest,'recommended_action':action,'source':'manual/assisted profile data'},
      'ai_mode':'llm+local' if USE_LLM else 'explainable-local-analysis',
      'ai_summary':build_summary(category,segment,metrics,themes,audience),
      'recommendations':recommendations(metrics,themes,segment,category)}
    if USE_LLM:
        try: result['llm_insights']=call_llm_classifier(raw)
        except Exception as e: result['llm_insights_error']=str(e)
    return result

def recommendations(metrics,themes,segment,category):
    out=[]
    er=metrics.get('engagement_rate_percent')
    if er is None: out.append('Add verified follower, like and comment metrics to calculate engagement accurately.')
    elif er<2: out.append('Test stronger calls-to-action, short-form video and community prompts to improve engagement.')
    else: out.append('Keep the formats that generate interaction and repeat high-performing content patterns.')
    if metrics.get('posts_per_week') is not None and metrics['posts_per_week']<2: out.append('Increase consistency toward 2–4 posts per week.')
    if 'promotions/offers' not in themes: out.append('Test a measurable offer or campaign CTA and track response.')
    if segment=='B2B': out.append('Use case studies, proof points and lead-oriented CTAs for B2B conversion.')
    else: out.append('Use product proof, testimonials and local/community signals to strengthen B2C conversion.')
    return out[:4]

def _guess_username(url):
    m=re.search(r'instagram\.com/([A-Za-z0-9_.]+)',url)
    return m.group(1) if m else 'unknown'

def call_llm_classifier(raw):
    import anthropic
    client=anthropic.Anthropic()
    prompt=f'''Analyse this public Instagram business profile. Do not invent metrics. Profile URL: {raw.get("profile_url")} Bio: {raw.get("bio")} Category: {raw.get("category_hint")} Captions: {json.dumps(raw.get("captions",[]))}. Return JSON with business_description, primary_category, likely_services, content_strategy_summary, target_audience, risks, opportunities.'''
    response=client.messages.create(model='claude-sonnet-4-6',max_tokens=700,messages=[{'role':'user','content':prompt}])
    text=response.content[0].text.strip().strip('```json').strip('```').strip()
    return json.loads(text)
