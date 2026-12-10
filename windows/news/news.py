# Module: windows/news/news.py
# Purpose: News & Macro Headlines workspace view and expandable headline card renderer.
#          Pins the top-3 importance-scored stories of the day above the chronological stream.
# Used by: app.py when News & Macro Headlines workspace is selected.

import streamlit as st
from data_sources.news.yahoo_rss import fetch_yahoo_news


def render_headline_expanders(items, key_prefix, category_tag):
    for i, article in enumerate(items):
        headline = f"[{article['country']}] {article['title'] or 'Untitled article'}"
        with st.expander(headline, expanded=False):
            st.caption(f"**{article['publisher']}** · *{article['time']}*")
            if article["summary"]:
                st.write(article["summary"])
            if article["link"]:
                st.link_button("Read full story", article["link"], key=f"{key_prefix}_{category_tag}_{i}")


def render_news_section(category="markets"):
    col_hdr, col_btn = st.columns([4, 1])
    with col_hdr:
        st.subheader("World Headlines" if category == "world" else "Financial Markets & Macro News")
        st.caption("Extracted live from Yahoo News & Yahoo Finance · Country-tagged · Top 3 of the day pinned first")
    with col_btn:
        if st.button("Refresh", key=f"btn_refresh_{category}", width="stretch"):
            fetch_yahoo_news.clear()
            st.rerun()

    search_query = st.text_input("Filter headlines by keyword or country code (e.g. FR, UK, Fed, CPI)...", key=f"search_{category}").strip().lower()
    news_list = fetch_yahoo_news(category)
    if not news_list:
        st.warning("No articles found right now. Click Refresh to retry.")
        return

    # EXPLICATION: Split fetched RSS stories into Top-3 importance-scored headlines vs chronological stream,
    # then apply live case-insensitive keyword/country filtering.
    top_stories = [a for a in news_list if a.get("is_top3")]
    other_stories = [a for a in news_list if not a.get("is_top3")]
    if search_query:
        top_stories = [a for a in top_stories if search_query in f"[{a['country']}] {a['title']}".lower() or search_query in a["summary"].lower()]
        other_stories = [a for a in other_stories if search_query in f"[{a['country']}] {a['title']}".lower() or search_query in a["summary"].lower()]

    st.write(f"Showing **{len(top_stories) + len(other_stories)}** headlines:")
    if top_stories:
        st.markdown("#### Top 3 Stories of the Day")
        render_headline_expanders(top_stories, "news_top", category)
    if other_stories:
        if top_stories:
            st.divider()
        st.markdown("#### More Headlines")
        render_headline_expanders(other_stories, "news_rest", category)
