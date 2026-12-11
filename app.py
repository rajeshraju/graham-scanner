import os
import pandas as pd
import streamlit as st
import yfinance as yf
import plotly.express as px
from scanner import sec_map, sec_eps, evaluate, sp500

st.set_page_config(page_title='Graham | Value Research',page_icon='📈',layout='wide')
st.markdown('''<style>
.block-container {max-width:1400px;padding-top:2.5rem} [data-testid="stMetric"] {background:#162132;border:1px solid #29394e;border-radius:14px;padding:18px} .eyebrow {color:#60a5fa;letter-spacing:.18em;font-size:12px;font-weight:700} 
</style>''',unsafe_allow_html=True)
@st.cache_data(ttl=86400,show_spinner=False)
def mapping(email): return sec_map(email)
@st.cache_data(ttl=900,show_spinner=False)
def quote(ticker): return yf.Ticker(ticker).info
@st.cache_data(ttl=86400,show_spinner=False)
def history(ticker,email): return sec_eps(ticker,mapping(email),email)
@st.cache_data(ttl=86400,show_spinner=False)
def universe(): return sp500()

with st.sidebar:
    st.header('Research settings')
    mode=st.radio('Mode',['Single stock','Compare tickers','S&P 500 scan'])
    email=st.text_input('SEC contact email',value=os.getenv('SEC_CONTACT_EMAIL',''))
    if mode=='Single stock': raw=st.text_input('Ticker','AAPL')
    elif mode=='Compare tickers': raw=st.text_area('Tickers (comma separated)','AAPL, MSFT, INTC')
    else: count=st.slider('Number of constituents',10,503,100)
    margin=st.slider('Minimum margin of safety (%)',0,75,0)
    run=st.button('Run analysis',type='primary',use_container_width=True)
    st.caption('Sources: Yahoo Finance, SEC EDGAR and Wikipedia. Quotes may be delayed.')

st.markdown('<div class="eyebrow">VALUE RESEARCH / EQUITY SCREENER</div>',unsafe_allow_html=True)
st.title('Graham Value Scanner')
st.caption('Fundamental valuation • Earnings quality • Margin of safety')
if run:
    if '@' not in email or email.endswith('@example.com'):
        st.error('Enter a valid contact email for SEC fair-access requests.')
    else:
        try:
            tickers=universe()[:count] if mode=='S&P 500 scan' else list(dict.fromkeys(x.strip().upper().replace('.','-') for x in raw.replace('\n',',').split(',') if x.strip()))
            if not tickers: raise ValueError('Enter at least one ticker.')
        except Exception as e:
            st.error(f'Could not load ticker list: {e}'); tickers=[]
        if tickers:
            results=[]; errors=[]
            progress=st.progress(0,text='Starting research')
            for i,t in enumerate(tickers):
                try:
                    info=quote(t)
                    preliminary=evaluate(t,info,{},margin)
                    h={}
                    # Only fetch SEC history for discounted names in bulk market mode.
                    if mode!='S&P 500 scan' or (preliminary['margin'] is not None and preliminary['margin']>0 and preliminary['margin']>=margin):
                        try: h=history(t,email)
                        except Exception as e: errors.append(f'{t}: SEC history unavailable ({e})')
                    results.append(evaluate(t,info,h,margin))
                except Exception as e: errors.append(f'{t}: quote unavailable ({e})')
                progress.progress((i+1)/len(tickers),text=f'Processed {i+1}/{len(tickers)} · {t}')
            st.session_state['results']=results; st.session_state['errors']=errors; st.session_state['total']=len(tickers); st.session_state['bulk']=mode=='S&P 500 scan'; st.session_state['threshold']=margin

results=st.session_state.get('results',[])
if not results:
    st.info('Choose a research mode, enter your SEC contact email, and run analysis.')
else:
    st.caption(f"Last run: {st.session_state['total']} requested · {st.session_state['threshold']}% minimum margin · {len(results)} returned")
    a,b,c,d=st.columns(4)
    a.metric('Analyzed',len(results)); b.metric('Strong candidates',sum(x['signal']=='GREEN' for x in results)); c.metric('Moderate candidates',sum(x['signal']=='YELLOW' for x in results)); d.metric('Unavailable valuation',sum(x['signal']=='N/A' for x in results))
    tab,detail=st.tabs(['Screening results','Company analysis'])
    with tab:
        selected=st.multiselect('Show signals',['GREEN','YELLOW','RED','N/A'],default=['GREEN','YELLOW'] if st.session_state['bulk'] else ['GREEN','YELLOW','RED','N/A'])
        rows=[{'Signal':x['signal'],'Ticker':x['ticker'],'Company':x['name'],'Price':x['price'],'Graham Number':x['graham_number'],'Margin %':x['margin'],'Score':x['score'],'Unknown checks':sum(v is None for v in x['checks'].values()),'Sector':x['sector']} for x in results if x['signal'] in selected]
        df=pd.DataFrame(rows,columns=['Signal','Ticker','Company','Price','Graham Number','Margin %','Score','Unknown checks','Sector'])
        if not df.empty:
            df=df.sort_values(['Signal','Margin %'],ascending=[True,False],key=lambda s:s.map({'GREEN':0,'YELLOW':1,'RED':2,'N/A':3}) if s.name=='Signal' else s)
            colors={'GREEN':'#39d98a','YELLOW':'#f5c451','RED':'#f87171','N/A':'#94a3b8'}
            st.dataframe(df.style.map(lambda v:f'color:{colors.get(v,"white")};font-weight:bold',subset=['Signal']),hide_index=True,use_container_width=True,column_config={'Price':st.column_config.NumberColumn(format='$%.2f'),'Graham Number':st.column_config.NumberColumn(format='$%.2f'),'Margin %':st.column_config.NumberColumn(format='%.2f%%')})
        else: st.info('No results match the selected signals.')
        st.download_button('Export visible results · CSV',df.to_csv(index=False),'graham_results.csv','text/csv')
        if st.session_state['bulk']: st.caption('Bulk scan skips SEC history for stocks outside the price/margin filter. Their scores are partial. The first N constituents are a subset, not a representative sample.')
    with detail:
        ticker=st.selectbox('Select company',[x['ticker'] for x in results]); x=next(x for x in results if x['ticker']==ticker)
        st.subheader(x['name']); st.write(f"{x['signal']} · {x['sector']}")
        fmt=lambda v,p='$',s='': 'N/A' if v is None else f'{p}{v:,.2f}{s}'
        a,b,c,d=st.columns(4); a.metric('Market price',fmt(x['price'])); b.metric('Graham Number',fmt(x['graham_number'])); c.metric('Margin of safety',fmt(x['margin'],'','%')); d.metric('Graham score',f"{x['score']}/8")
        left,right=st.columns(2)
        with left:
            st.subheader('Defensive checklist')
            for label,v in x['checks'].items(): st.write(('🟢 Pass' if v is True else '🔴 Fail' if v is False else '⚪ Unknown')+' — '+label)
        with right:
            st.subheader('Annual earnings per share')
            if x['history']:
                h=pd.DataFrame({'Year':list(x['history']),'EPS':list(x['history'].values())}); fig=px.bar(h,x='Year',y='EPS',template='plotly_dark',color_discrete_sequence=['#60a5fa']); fig.update_xaxes(type='category'); st.plotly_chart(fig,use_container_width=True)
            else: st.info('SEC earnings history not available or not requested.')
            st.caption('EPS growth: '+fmt(x['growth'],'','%'))
        st.caption('SEC historical EPS may require split adjustments and fiscal-year verification. Banks, insurers and REITs need sector-specific analysis.')
if st.session_state.get('errors'):
    with st.expander('Data source warnings'): st.write('\n\n'.join(st.session_state['errors']))
st.divider(); st.caption('Research only. Graham Number is a screening estimate, not a target price or investment recommendation. Missing information is not counted as a pass.')
