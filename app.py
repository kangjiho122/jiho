import ssl
# SSL 보안 인증서 오류 원천 차단
ssl._create_default_https_context = ssl._create_unverified_context

import streamlit as st
import FinanceDataReader as fdr
import pandas as pd

st.set_page_config(layout="wide")
st.title("🗂️ 국내 주식 전 테마/업종 자동 분류 대시보드")
st.write("대한민국 시장의 모든 업종과 테마를 자동으로 분류하여 상승률 순으로 보여줍니다.")

@st.cache_data(ttl=600)  # 10분간 데이터 기억
def get_all_market_data():
    try:
        # 1. 대한민국 주식 시장(KRX) 전체 종목의 실시간 주가 데이터 수집
        df_all = fdr.StockListing('KRX')
        
        # [업데이트] 등락률 관련 컬럼명이 버전마다 다를 수 있어서 안전하게 매핑합니다.
        # 원래 'Chg'였던 컬럼이 'Changes' 등으로 바뀔 수 있어서 존재하는 이름으로 선택합니다.
        col_map = {}
        for c in df_all.columns:
            if c in ['Code', '종목코드', '티커']: col_map[c] = '종목코드'
            elif c in ['Name', '종목명']: col_map[c] = '종목명'
            elif c in ['Market', '시장']: col_map[c] = '시장'
            elif c in ['Close', '종가', '현재가']: col_map[c] = '현재가'
            elif c in ['Volume', '거래량']: col_map[c] = '거래량'
            elif c in ['Chg', 'Changes', 'Change', '등락률', '변동률']: col_map[c] = '등락률'
            
        # 매핑된 컬럼만 선택해서 이름 변경
        df_all = df_all[list(col_map.keys())].rename(columns=col_map)
        
        # 등락률이 퍼센트(%) 형태가 아닌 소수점 형태(예: 0.05)로 들어오는 경우 100을 곱해줍니다.
        if df_all['등락률'].max() <= 1.0 and df_all['등락률'].min() >= -1.0:
            df_all['등락률'] = df_all['등락률'] * 100
        
        # 2. 한국거래소(KRX) 공식 업종 마스터 정보 가져오기 (가장 에러 없는 주소로 변경)
        url = 'http://kind.krx.co.kr/corpgeneral/corpList.do?method=download'
        df_master = pd.read_html(url, header=0, encoding='euc-kr')[0]
        df_master = df_master[['회사명', '업종']]
        df_master.columns = ['종목명', '업종 분류']
        
        # 3. 데이터 합치기
        final_df = pd.merge(df_all, df_master, on='종목명', how='left')
        final_df['업종 분류'] = final_df['업종 분류'].fillna('기타/미분류')
        
        return final_df
    except Exception as e:
        st.error(f"데이터를 통합하는 과정에서 오류 발생: {e}")
        return None

# 데이터 가져오기
df = get_all_market_data()

if df is not None and not df.empty:
    st.success("📊 대한민국 전 종목 및 업종 분류 데이터를 성공적으로 통합했습니다!")
    
    # ----------------------------------------------------
    # 기능 1: 사용자가 직접 테마/업종을 검색하는 칸
    # ----------------------------------------------------
    st.divider()
    st.subheader("🔍 원하는 테마/업종 검색하기")
    
    search_keyword = st.text_input("찾고 싶은 업종을 입력하세요 (예: 반도체, 자동차, 제약, 항공, 소프트웨어)")
    
    if search_keyword:
        filtered_df = df[df['업종 분류'].str.contains(search_keyword, na=False)]
        
        if not filtered_df.empty:
            matched_sectors = filtered_df['업종 분류'].unique()
            st.write(f"🎯 매칭된 공식 업종 카테고리: **{', '.join(matched_sectors)}**")
            st.write(f"👉 **총 {len(filtered_df)}개**의 관련 종목이 상승률 순으로 정렬되었습니다.")
            
            st.dataframe(filtered_df.sort_values(by="등락률", ascending=False).style.format({'등락률': '{:.2f}%', '현재가': '{:,}원', '거래량': '{:,}'}), use_container_width=True, height=400)
        else:
            st.warning(f"'{search_keyword}' 문구가 포함된 업종 카테고리를 찾지 못했습니다.")
            
    # ----------------------------------------------------
    # 기능 2: 오늘 어떤 테마(업종) 전체가 가장 핫한지 한눈에 순위 보기
    # ----------------------------------------------------
    st.divider()
    st.subheader("🔥 오늘 평균 상승률이 가장 높은 업종 순위")
    
    sector_summary = df.groupby('업종 분류').agg(
        업종평균등락률=('등락률', 'mean'),
        포함종목수=('종목명', 'count')
    ).reset_index()
    
    # 너무 종목이 적은 업종은 제외하고 정렬
    sector_summary = sector_summary[sector_summary['포함종목수'] >= 3]
    top_sectors = sector_summary.sort_values(by="업종평균등락률", ascending=False)
    
    st.dataframe(top_sectors.style.format({'업종평균등락률': '{:.2f}%'}), use_container_width=True, height=300)

else:
    st.warning("데이터 로딩에 실패했습니다. 페이지를 새로고침해 보세요.")