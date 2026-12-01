# SEO B — direct application discoverability (candidate)

Supersedes the proposed dedicated Climate Analyzer landing page. The existing Home, Tools and Documentation pages remain the only entry/support routes changed here. All three expose direct descriptive links to the original Streamlit URL. No mandatory intermediate page, auto-redirect or duplicate landing route is added.

Home and Tools describe supported features in visible HTML; Documentation adds concise technical explanations grounded in tools/climate_analyzer/METHODOLOGY.md and retains links to method and validation evidence. Search-intent clusters now plan future scientific articles under documentation/climate/, not a tool landing page. The sitemap and all nine SEO A canonical URLs remain unchanged.

Streamlit's existing st.set_page_config page_title uses APP_BROWSER_TITLE. Change only that public title constant to include EPW Weather Data Analysis. The title appears in the browser after Streamlit initializes; this does not establish server-rendered crawler metadata or Google indexation. Do not inject a fake meta description into the app body, manipulate host HTML with JS, or claim a Google snippet has been verified.

The publication gate remains blocked. Candidate PR stacks on SEO A; no deployment, Google submission, analytics, tracking, paid promotion, or institutional endorsement. No change to scientific calculation, application navigation, language selection or R2.24. Browser qualification tests direct local app entry/title. Actual search performance requires verified Search Console access later.
