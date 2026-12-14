from pathlib import Path
import json,hashlib
import numpy as np
import pandas as pd
import streamlit as st
import backend
import optimizer_core as opt
from brief_parser import parse_brief, review_rows
ROOT=Path(__file__).parent
st.set_page_config(page_title='FilmSlate.AI | Studio acquisition desk',page_icon=':material/movie:',layout='wide')
st.title('FilmSlate.AI')
st.markdown('### A considered slate starts with a clear brief.')
st.caption('STUDIO ACQUISITION DESK · Festival discovery, forecast review, and constrained slate selection')
st.session_state.setdefault('scenarios', [])

@st.cache_data
def lineup_data():return pd.read_excel(ROOT/'data/festival_lineups.xlsx',sheet_name='films')

@st.cache_data
def reference_data():return pd.read_csv(ROOT/'data/film_features_v2.csv',low_memory=False)

st.header('1. Choose and score a festival slate')
st.caption('Choose the opportunity set. Predictions run only when you request them.')
mode=st.segmented_control('Source',['Included festival lineup','Upload a slate'],default='Included festival lineup',key='source')
lineup=lineup_data()
if mode=='Upload a slate':
    uploaded=st.file_uploader('Festival slate CSV or Excel workbook',type=['csv','xlsx'])
    st.caption('IMDb IDs are the safest key. ID-only uploads use bundled metadata when available. For new films supply Title, imdb_id, Release Date (or release_year), Runtime (mins), Genres and supporting metadata.')
    if uploaded is None:st.info('Upload a slate to begin.');st.stop()
    try:
        if uploaded.name.lower().endswith('.xlsx'):
            book=pd.ExcelFile(uploaded);sheet='films' if 'films' in book.sheet_names else book.sheet_names[0]
            lineup=pd.read_excel(book,sheet_name=sheet)
        else:lineup=pd.read_csv(uploaded,low_memory=False)
    except Exception as exc:st.error(f'Could not read the file: {exc}');st.stop()
cols=st.columns(3)
if 'festival' in lineup:
    festival=cols[0].selectbox('Festival',sorted(lineup.festival.dropna().astype(str).unique()),key='festival')
    filtered=lineup.loc[lineup.festival.astype(str).eq(festival)].copy()
else:
    festival=cols[0].text_input('Festival name',value='Uploaded festival')
    filtered=lineup.copy()
if 'year' in filtered:
    years=sorted(pd.to_numeric(filtered.year,errors='coerce').dropna().astype(int).unique(),reverse=True)
    if not years:st.error('No valid festival years.');st.stop()
    year=cols[1].selectbox('Festival year',years,index=years.index(2022) if 2022 in years else 0,key='festival_year')
    filtered=filtered.loc[pd.to_numeric(filtered.year,errors='coerce').eq(year)]
else:year=int(cols[1].number_input('Festival year',min_value=2000,max_value=2100,value=2025,step=1))
if 'section' in filtered:
    section=cols[2].selectbox('Section',['All listed sections',*sorted(filtered.section.dropna().astype(str).unique())],key='section')
    if section!='All listed sections':filtered=filtered.loc[filtered.section.eq(section)]
else:section='Uploaded slate'
filtered=filtered.reset_index(drop=True)
key=hashlib.sha256(filtered.to_csv(index=False).encode()+f'{festival}|{year}'.encode()).hexdigest()
st.write(f'**{len(filtered)} films** selected.')
st.caption('Historical demonstration · Model overlap and full-corpus text-feature leakage remain. Current metadata is not verified as acquisition-time information.')
with st.expander('How to interpret these forecasts'):
    st.markdown('These saved models may overlap the selected years. The original risk text features were fitted on the full corpus, including test years. Reproducing those features preserves inference but does not remove evaluation leakage. Current metadata and lifetime grosses are not verified acquisition-date snapshots. Treat this as a retrospective project demonstration.')
if st.button('Prepare features & run all three models',type='primary',disabled=filtered.empty,key='score'):
    st.session_state.pop('optimization',None)
    try:
        with st.spinner('Preparing features and scoring awards, risk and revenue. First run also verifies the recovered text basis and revenue package…'):
            result,logs=backend.score(filtered,festival,year)
        st.session_state['scored']=(key,result,logs)
        st.session_state.scenarios=[]
    except Exception as exc:st.error(str(exc));st.stop()
if 'scored' not in st.session_state or st.session_state.scored[0]!=key:
    st.caption('Run predictions to continue to studio preferences. No scored-file uploads or notebook switching are needed.');st.stop()
_,result,logs=st.session_state.scored
count=int(result.get('all_three_scored',pd.Series(False,index=result.index)).sum())
coverage=st.columns(3)
coverage[0].metric('Films in this slate',len(result),border=True)
coverage[1].metric('Complete predictions',count,border=True)
coverage[2].metric('Need attention',len(result)-count,border=True)
if count<len(result):
    st.warning(f'{len(result)-count} film(s) have incomplete predictions. They remain in the lineup and cannot enter optimization.')
preview=[c for c in ['title','feature_preparation','predicted_box_office_2025_usd','nomination_probability','win_probability','underperformance_probability','preparation_status','awards_status','risk_status','revenue_status'] if c in result]
with st.expander('Review all film predictions and coverage'):
    st.dataframe(result[preview],hide_index=True,width='stretch',alt='Film predictions and preparation statuses, including incomplete rows')
    st.download_button('Download predictions',result.to_csv(index=False),'festival_predictions.csv','text/csv')
with st.expander('Preparation and model verification logs'):
    for name,log in logs.items():st.text(name);st.code(log,language='text')
if not count:st.warning('No fully scored candidates. Resolve the preparation statuses above.');st.stop()
# The feature file supplements historical inputs; new raw-film metadata is already in result.
reference=reference_data()
try:pool,excluded=opt.prepare(result,reference)
except ValueError as exc:st.error(str(exc));st.stop()
if len(excluded):
    with st.expander(f'{len(excluded)} films not eligible for optimization'):
        st.dataframe(excluded[['title','eligibility_reason']],hide_index=True,alt='Films excluded from optimization and their reasons')
st.header('2. Define the studio’s acquisition brief')
st.caption('Hard requirements determine which slates are feasible. Preferences rank the feasible slates.')
st.caption('All spending is in 2025 USD. Acquisition fees are hypothetical scenario prices for comparable worldwide, all-media rights, not actual asking prices. Marketing and distribution costs are excluded.')
genres=sorted(set().union(*pool.genres.map(opt.tokens)))
language_options=sorted(pool.language.dropna().unique())
names=dict(zip(pool.imdb_id,pool.title))
defaults=dict(budget_m=10.,film_count=min(3,len(pool)),cost_basis='high',runtime_min=0,runtime_max=240,
              genres=[],exclude_genres=[],languages=[],box_priority=3,awards_priority=3,risk_priority=3,
              awards_metric='nomination',include_ids=[],exclude_ids=[])
# New slates can have different vocabularies and available film IDs.
if st.session_state.get('brief_slate_key')!=key:
    for field,value in defaults.items():st.session_state[field]=value
    st.session_state.brief_slate_key=key
    st.session_state.pop('brief_draft',None)
for field,value in defaults.items():st.session_state.setdefault(field,value)

with st.container(border=True):
    st.subheader('Start with a brief, or use the controls below')
    st.caption('Offline brief assistant · No LLM connection or external requests. Use explicit statements separated by semicolons. Every proposed setting is reviewed before use.')
    brief=st.text_area('Describe the acquisition brief',key='brief_text',height=100,
        placeholder='3 films; budget $10M; runtime 90–120 minutes; no Horror; prioritize awards')
    with st.expander('Supported requests and interpretation'):
        st.markdown('Examples: **3 films; budget $10M; runtime 90–120 minutes; no Horror; only Drama or Comedy; only French; prioritize awards.** Use the language codes shown below for other original languages. Runtime ranges are inclusive. “Under 120 minutes” becomes a maximum of 119 because this control uses whole minutes.')
        st.markdown('“Prioritize” proposes a weight of **5/5** for that objective and leaves other weights unchanged. Set an exact weight with **awards priority 4**. A priority is a ranking preference, not a guaranteed outcome. “Only Drama” is a hard per-film filter; “prefer Drama” is unsupported as a soft preference.')
        st.markdown('Quoted exact eligible titles are supported: **must include "Triangle of Sadness"**. Unspecified fields retain their existing submitted values. Applying a new brief changes only the proposed controls; review the complete form before optimization.')
        st.caption('An LLM provider has not been configured. A future connection should return the same allowlisted settings and supporting phrases, validate them locally, and use this same review step. It must not create predictions or change optimizer rules.')
    if st.button('Extract settings for review',key='extract_brief'):
        if not brief.strip():st.info('Enter an acquisition brief first, or use the manual controls below.')
        else:
            draft=parse_brief(brief,genres,language_options,names,len(pool))
            st.session_state.brief_draft=dict(draft,source=brief,slate_key=key)
            st.session_state.brief_ack=False
            st.session_state.pop('brief_applied_source',None)
    draft=st.session_state.get('brief_draft')
    if draft:
        stale=draft['source']!=brief or draft['slate_key']!=key
        applied=st.session_state.get('brief_applied_source')==(key,draft['source'])
        draft_heading=st.empty()
        draft_heading.markdown('**Extracted settings — applied earlier; controls below remain editable**' if applied else '**Proposed changes — not yet applied to the controls**')
        if draft['settings']:
            st.dataframe(pd.DataFrame(review_rows(draft)),hide_index=True,width='stretch',alt='Proposed brief settings separated into hard requirements and ranking preferences with their source phrases')
        else:st.info('No supported settings extracted. Use the manual controls or rewrite the brief with the examples above.')
        for error in draft['errors']:st.error(error)
        if draft['unresolved']:
            st.warning('Some requests remain unresolved and will not be enforced. Review each one before applying any recognized settings.')
            for item in draft['unresolved']:
                st.text(f"{item['request']} — {item['reason']}")
        acknowledged=st.checkbox('Apply only the recognized settings; I understand unresolved requests will not be enforced.',key='brief_ack') if draft['unresolved'] else True
        if stale:st.info('The brief changed. Extract it again before applying settings.')
        if st.button('Apply reviewed settings to controls',key='apply_brief',disabled=stale or bool(draft['errors']) or not draft['settings'] or not acknowledged):
            for field,value in draft['settings'].items():st.session_state[field]=value
            st.session_state.brief_applied_source=(key,draft['source'])
            draft_heading.markdown('**Extracted settings — applied to the editable controls below**')
            st.success('Settings applied below. Review or edit the complete acquisition brief, then choose Find optimal slate. No optimization has run yet.')
with st.form('preferences'):
    st.subheader('Hard requirements')
    a,b,c=st.columns(3)
    money=a.number_input('Acquisition budget ($M)',min_value=.01,step=.5,key='budget_m')
    number=b.number_input('Number of films',min_value=1,max_value=len(pool),step=1,key='film_count')
    basis=c.selectbox('Budget price basis',['high','base'],format_func=lambda x:'Upper estimate' if x=='high' else 'Base estimate',key='cost_basis')
    a,b=st.columns(2)
    minruntime=a.number_input('Minimum runtime per film (minutes)',min_value=0,key='runtime_min')
    maxruntime=b.number_input('Maximum runtime per film (minutes)',min_value=1,key='runtime_max')
    st.caption('Both bounds are inclusive and apply to every selected film. Unknown runtimes fail this filter. Minimum must not exceed maximum.')
    a,b=st.columns(2)
    chosen_genres=a.multiselect('Include any selected genre',genres,key='genres',help='Each selected film must match at least one chosen genre. Leave blank for all genres.')
    languages=b.multiselect('Original languages',language_options,key='languages')
    st.subheader('Preferences')
    st.caption('0 = no priority · 5 = highest priority. These weights change ranking; they do not guarantee a genre, revenue floor, award, or risk ceiling.')
    a,b,c=st.columns(3)
    rw=a.slider('Box-office priority',0,5,key='box_priority');aw=b.slider('Awards priority',0,5,key='awards_priority');riskw=c.slider('Lower-risk priority',0,5,key='risk_priority')
    metric=st.selectbox('Awards measure',['nomination','win'],key='awards_metric')
    st.caption('Underperformance means box office below twice production budget. Prioritizing lower risk favors films with lower predicted underperformance probability; it does not impose a maximum risk.')
    with st.expander('Additional requirements'):
        excluded_genres=st.multiselect('Exclude any selected genre',genres,key='exclude_genres')
        riskcap=st.slider('Maximum average film underperformance probability',0.,1.,1.,.05)
        sharecap=st.slider('Maximum share of budget per film',.05,1.,1.,.05)
        quota=st.selectbox('Required genre',['None',*genres])
        quota_n=st.number_input('Minimum films in required genre',min_value=0,max_value=len(pool),value=0)
        known=st.checkbox('Use reported production budgets only')
        include=st.multiselect('Must include films',list(names),format_func=lambda iid:str(names[iid]),key='include_ids')
        exclude=st.multiselect('Exclude films',list(names),format_func=lambda iid:str(names[iid]),key='exclude_ids')
    with st.expander('Acquisition-price scenario'):
        st.caption('Base = a × production budget + b × predicted box office. Coefficients are editable assumptions, not estimated market rates. Range multipliers are not confidence bounds.')
        a,b,c,d=st.columns(4)
        pa=a.number_input('a: budget coefficient',min_value=0.,value=.20,step=.05)
        pb=b.number_input('b: gross coefficient',min_value=0.,value=.05,step=.01)
        pl=c.number_input('Lower / base',min_value=0.,max_value=1.,value=.60,step=.1)
        ph=d.number_input('Upper / base',min_value=1.,value=1.50,step=.1)
    scenario_name=st.text_input('Scenario name',placeholder='For example: Awards focus',key='scenario_name')
    submitted=st.form_submit_button('Find optimal slate',type='primary',key='optimize')
if submitted:
    try:
        if quota=='None' and quota_n:raise ValueError('Choose a required genre or set its minimum count to zero.')
        cfg=dict(budget=money*1e6,min_films=number,max_films=number,cost_basis=basis,genres=chosen_genres,
            exclude_genres=excluded_genres,languages=languages,runtime_min=minruntime,runtime_max=maxruntime,use_runtime=True,
            priorities=[rw,aw,riskw],awards_metric=metric,max_mean_risk=riskcap,max_film_budget_share=sharecap,
            required_genre=None if quota=='None' else quota,required_genre_count=quota_n,
            reported_budget_only=known,include_ids=include,exclude_ids=exclude)
        priced=opt.price(pool,pa,pb,pl,ph)
        selected,summary=opt.solve(priced,cfg)
        st.session_state.optimization=(key,selected,summary,cfg,dict(a=pa,b=pb,low=pl,high=ph))
        scenarios=[s for s in st.session_state.scenarios if s['key']==key]
        scenario_id=st.session_state.get('scenario_sequence',0)+1
        st.session_state.scenario_sequence=scenario_id
        scenarios.append(dict(id=scenario_id,key=key,name=scenario_name.strip() or f'Scenario {scenario_id}',selected=selected.copy(),summary=summary.copy(),cfg=cfg.copy(),prices=dict(a=pa,b=pb,low=pl,high=ph)))
        st.session_state.scenarios=scenarios[-5:]
        st.session_state.review_scenario=scenario_id
    except (ValueError,RuntimeError) as exc:st.error(str(exc));st.session_state.pop('optimization',None)
st.header('3. Review and compare recommended slates')
scenarios=[s for s in st.session_state.scenarios if s['key']==key]
if not scenarios:
    st.info('Define your brief above, then find an optimal slate. Adjust the brief and run again to compare up to five scenarios in this session.')
else:
    labels={s['id']:f"{s['name']} · run {s['id']}" for s in scenarios}
    review=st.selectbox('Recommended scenario',list(labels),format_func=lambda sid:str(labels[sid]),key='review_scenario')
    snapshot=next(s for s in scenarios if s['id']==review)
    selected,summary,cfg,prices=(snapshot[c] for c in ['selected','summary','cfg','prices'])
    st.caption('Result reflects the last submitted settings. Objective: highest combined preference score under your requirements, not profit maximization.')
    a,b,c=st.columns(3)
    a.metric('Assumed base acquisition total',f"${summary['base_spend']/1e6:.2f}M")
    b.metric('Assumed acquisition range',f"${summary['low_spend']/1e6:.2f}–{summary['high_spend']/1e6:.2f}M")
    c.metric('Mean film underperformance probability',f"{summary['mean_underperformance_probability']:.1%}")
    if summary['high_spend']>cfg['budget']+.01:st.warning('The upper price scenario exceeds the budget. Use upper-price basis to constrain it.')
    st.caption(f"Submitted brief: {cfg['min_films']} films · {cfg['runtime_min']}–{cfg['runtime_max']} minutes per film · ${cfg['budget']/1e6:.2f}M budget · {cfg['cost_basis']} price basis. Cards reflect this saved scenario, not unsubmitted edits above.")
    for _,film in selected.iterrows():
        with st.container(border=True):
            left,right=st.columns([2,1])
            left.subheader(str(film.title))
            left.caption(f"{film.genres} · Original language: {film.language} · {film.runtime:g} minutes")
            right.metric('Assumed acquisition range',f"${film.acquisition_low_2025_usd/1e6:.2f}–{film.acquisition_high_2025_usd/1e6:.2f}M")
            a,b,c,d=st.columns(4)
            a.metric('Box-office forecast',f'${film.predicted_box_office_2025_usd/1e6:.2f}M')
            b.metric('Oscar nomination',f'{film.nomination_probability:.1%}')
            c.metric('Oscar win',f'{film.win_probability:.1%}')
            d.metric('Underperformance',f'{film.underperformance_probability:.1%}')
            if film.budget_is_estimated==1:st.caption('Price input includes an estimated production budget.')
    with st.expander('Selection details and submitted settings'):
        st.dataframe(selected,hide_index=True,width='stretch',alt='Selected films with prices, forecasts, and optimizer scores for the saved scenario')
        st.json(dict(constraints=cfg,price_assumptions=prices))
    st.caption('Film-level risk means box office below twice production budget. The mean is not portfolio loss probability. Costs and prediction uncertainty can change the selected slate.')
    st.download_button('Download selected slate',selected.to_csv(index=False),'optimal_slate.csv','text/csv')
    st.download_button('Download scenario settings',json.dumps({'constraints':cfg,'price_assumptions':prices,'summary':summary},default=str,indent=2),'scenario.json','application/json')
    st.subheader('Compare your scenarios')
    st.caption('Each row is an optimum for its own submitted brief. Changing priorities or assumptions can change the recommendation. History stays in this browser session; the five latest successful runs are retained.')
    rows=[{'Scenario':labels[s['id']],'Films':', '.join(s['selected'].title),'Runtime bounds':f"{s['cfg']['runtime_min']}–{s['cfg']['runtime_max']} min",'Budget ($M)':s['cfg']['budget']/1e6,'Price basis':s['cfg']['cost_basis'],'Priorities (box office / awards / lower risk)':str(s['cfg']['priorities']),'Assumed base ($M)':s['summary']['base_spend']/1e6,'Assumed low ($M)':s['summary']['low_spend']/1e6,'Assumed high ($M)':s['summary']['high_spend']/1e6,'Mean film risk':s['summary']['mean_underperformance_probability']} for s in scenarios]
    st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch',alt='Comparison of saved recommendations with their own budgets, runtime limits, priorities, assumed prices, and mean film risk')
