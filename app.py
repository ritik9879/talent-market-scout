import json
import re
import pandas as pd
import streamlit as st
from talent_scout import runner
from talent_scout.graph import default_graph

st.set_page_config(page_title='Talent Market Scout', page_icon='📊', layout='wide')
st.markdown('''<style>
.stApp {background:#0b1220;color:#e5eaf4;}
[data-testid="stSidebar"] {background:#111b30;}
.block-container {max-width:1250px;padding-top:2.5rem;}
.hero {padding:32px;border:1px solid #344363;border-radius:20px;background:linear-gradient(120deg,#172744,#252454);margin-bottom:24px;color:#f1f5ff;}
.hero h1 {font-size:38px;margin:8px 0;color:white;}
.hero p {color:#b8c7e4;margin:0;}
.eyebrow {color:#a5b4fc;font-size:12px;letter-spacing:2px;font-weight:700;}
[data-testid="stMetric"] {background:#142139;border:1px solid #30405d;border-radius:14px;padding:20px;}
[data-testid="stMetricValue"], [data-testid="stMetricLabel"] {color:#e5eaf4;}
[data-testid="stForm"] {background:#142139;border:1px solid #30405d;border-radius:16px;padding:24px;}
.stButton button,.stDownloadButton button,.stFormSubmitButton button {border-radius:10px;font-weight:600;}
.stMarkdown h1,.stMarkdown h2,.stMarkdown h3 {color:#e5eaf4;}
.stMarkdown p,.stMarkdown li,.stMarkdown td,.stMarkdown th {color:#dce5f5;}
[data-testid="stWidgetLabel"] p {color:#dce5f5;}
</style>''', unsafe_allow_html=True)

@st.cache_resource
def get_graph():
    return default_graph()

ss = st.session_state
graph = get_graph()
with st.sidebar:
    st.title('◈ Talent Scout')
    st.caption('MARKET INTELLIGENCE / AI AGENT')
    st.divider()
    st.markdown('**Research workspace**')
    st.caption('01 · Hiring request\n\n02 · Clarification & planning\n\n03 · Market analysis\n\n04 · Intelligence brief')
    st.divider()
    st.markdown('**Powered by**')
    st.caption('LangGraph · LangChain · Adzuna')
    st.caption('Evidence-backed insights from job postings. Coverage depends on source availability.')
    if 'cfg' in ss and st.button('＋ New research', use_container_width=True):
        ss.clear()
        st.rerun()

st.markdown('''<div class="hero"><div class="eyebrow">RECRUITMENT INTELLIGENCE PLATFORM</div><h1>Talent Market Scout</h1><p>Turn hiring requests into evidence-backed market intelligence.</p></div>''', unsafe_allow_html=True)

if 'cfg' not in ss:
    left,right = st.columns([2,1],gap='large')
    with left:
        st.subheader('Start a market study')
        with st.form('request'):
            role = st.text_input('Job role', placeholder='Data Analyst')
            location = st.text_input('Location', placeholder='Bangalore, India')
            c1,c2 = st.columns(2)
            seniority = c1.selectbox('Seniority', ['','Entry level','Mid level','Senior','Lead'])
            currency = c2.selectbox('Currency', ['','INR','USD','GBP','EUR','CAD','AUD'])
            approve = st.checkbox('Review the search plan before fetching')
            go = st.form_submit_button('Generate market brief →', type='primary', use_container_width=True)
        if go:
            if not role.strip() or not location.strip():
                st.warning('Enter both a role and location.')
            else:
                cfg = runner.new_config()
                details = {k:v for k,v in {'seniority':seniority,'currency':currency}.items() if v}
                try:
                    with st.spinner('Planning and researching the market…'):
                        result = runner.start(graph,cfg,role.strip(),location.strip(),details,approve)
                    ss.cfg,ss.result = cfg,result
                    st.rerun()
                except Exception:
                    st.error('Research could not start. Check API configuration and try again.')
    with right:
        st.subheader('What you will discover')
        for title,desc in [('Market demand','Relevant jobs, employers and posting freshness'),('Compensation','Disclosed salary and evidence quality'),('Skills intelligence','Frequently mentioned technical skills'),('Hiring outlook','Recommendations and confidence levels')]:
            with st.container(border=True):
                st.markdown('**'+title+'**')
                st.caption(desc)
else:
    pending = runner.pending_interrupt(graph,ss.cfg)
    if pending and pending['type']=='clarify':
        st.subheader('Clarify your hiring request')
        st.info('The agent needs your input before it can continue. Your research session is preserved.')
        with st.form('clarify'):
            answers = [st.text_input(q,key=f'q{i}_{q}') for i,q in enumerate(pending['questions'])]
            submit = st.form_submit_button('Continue research →',type='primary')
        if submit:
            if not all(a.strip() for a in answers):
                st.warning('Please answer each question.')
            else:
                with st.spinner('Resuming research…'):
                    ss.result = runner.resume(graph,ss.cfg,answers)
                st.rerun()
    elif pending and pending['type']=='approve_plan':
        st.subheader('Review your search strategy')
        st.info('Approve or edit the proposed search plan before the agent fetches postings.')
        with st.form('plan'):
            text = st.text_area('Search plan (JSON)',json.dumps(pending['plan'],indent=2),height=300)
            submit = st.form_submit_button('Approve & fetch postings →',type='primary')
        if submit:
            try:
                edited = json.loads(text)
                if not isinstance(edited,dict): raise ValueError()
            except (ValueError,TypeError):
                st.error('Enter a valid JSON object.')
                st.stop()
            changes = {k:v for k,v in edited.items() if v != pending['plan'].get(k)}
            with st.spinner('Fetching and analysing job postings…'):
                ss.result = runner.resume(graph,ss.cfg,changes or True)
            st.rerun()
    elif pending:
        st.warning('The agent is waiting for an unsupported input. Start a new research session.')
    else:
        md = ss.result['brief_markdown']
        brief = ss.result['brief']
        st.subheader(md.splitlines()[0].lstrip('# ').strip())
        sections = dict((m.group(1).strip(),m.group(2).strip()) for m in re.finditer(r'^## ([^\n]+)\n(.*?)(?=^## |\Z)',md,re.M|re.S))
        notes = sections.get('Run notes','')
        counts = re.search(r'Postings fetched:\s*(\d+);\s*analysed:\s*(\d+);\s*broadening retries:\s*(\d+)',notes)
        if counts:
            cols = st.columns(3)
            for c,label,value in zip(cols,['Postings fetched','Relevant jobs analysed','Search retries'],counts.groups()): c.metric(label,value)
        if 'Warnings:' in notes or 'unavailable' in sections.get('Summary','').lower():
            st.warning('This run has limitations. Review the run notes before using the findings.')
        overview,insights,evidence,run = st.tabs(['Overview','Insights & recommendations','Evidence','Run notes'])
        with overview:
            st.markdown('### Executive summary')
            st.markdown(sections.get('Summary','Summary unavailable.'))
            st.markdown('### Hiring outlook')
            st.markdown(sections.get('Hiring outlook','Not available.'))
        with insights:
            for name in ['Insights','Recommendations']:
                st.markdown('### '+name)
                st.markdown(sections.get(name,'Not available.'))
        with evidence:
            ev = sections.get('Evidence','')
            a,b = st.columns(2)
            for col,label,pattern in [(a,'Top employers',r'Top employers:\s*([^\n]+)'),(b,'Top skills',r'Top skills[^\n]*?:\s*([^\n]+)')]:
                with col:
                    st.markdown('### '+label)
                    match = re.search(pattern,ev)
                    if match:
                        if label=='Top employers': pairs = re.findall(r'(?:^|,\s*)([^,]+?)\s*\((\d+)\)',match.group(1))
                        else: pairs = re.findall(r'(?:^|,\s*)([^,]+?)\s+(\d+)\s*\([\d.]+%\)',match.group(1))
                        if pairs:
                            st.bar_chart(pd.DataFrame([(name.strip(),int(n)) for name,n in pairs],columns=['Name','Postings']).set_index('Name'))
            st.markdown(ev or 'No evidence available.')
        with run:
            st.markdown(notes or 'No run notes available.')
            with st.expander('Full original market brief'):
                st.markdown(md)
        st.divider()
        c1,c2 = st.columns(2)
        c1.download_button('Download JSON',json.dumps(brief,indent=2),'brief.json','application/json',use_container_width=True)
        c2.download_button('Download Markdown',md,'brief.md','text/markdown',use_container_width=True)
