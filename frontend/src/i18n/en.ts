// Every text of the interface in ENGLISH. The Arabic file (ar.ts) must have exactly the same keys:
// TypeScript checks this, because ar.ts is typed as `Dictionary` (the shape of this object).
// {name} in a text is replaced by a value:  t('areaRadius', { r: 500 })  ->  'Radius: 500 m'

export const en = {
  // ---------------------------------------------------------------- app shell (top bar)
  appTitle: 'PalGIS Assistant',
  appSubtitle: 'Spatial answers about Palestinian localities',
  pilotScope: 'Pilot: Ramallah & Al-Bireh',
  switchLanguage: 'العربية',
  switchLanguageShort: 'ع',
  switchLanguageLabel: 'Switch the interface to Arabic',
  pageAssistant: 'Assistant',
  pageReport: 'Report',
  pageDocuments: 'Documents',
  pagesLabel: 'Pages',
  skipToContent: 'Skip to the main content',
  loading: 'Loading…',

  // sample-data badge (golden rule 4: never present SAMPLE figures as official)
  sampleBadge: 'Sample data',
  sampleTitle: 'These are not official PCBS figures',
  sampleBody:
    'Some population figures are SAMPLE rows that let the app run before the real tables of the ' +
    'Palestinian Central Bureau of Statistics are loaded. They are marked “SAMPLE” wherever they ' +
    'appear. Do not use them for decisions.',
  sampleBanner: '⚠️ SAMPLE data loaded – the figures are not official PCBS figures.',

  // study-area chip
  studyAreaLabel: 'Study area',
  studyAreaNone: 'No study area yet',
  studyAreaNoneHint:
    'Choose a locality, click a point on the map or draw an area. You can also name a place in your question.',
  areaKindLocality: 'Locality',
  areaKindPoint: 'Point and radius',
  areaKindPolygon: 'Drawn area',
  areaRadius: 'Radius: {r} m',
  areaBoundarySource: 'Boundary: {source}',
  approximate: 'Approximate',

  // server status
  statusLabel: 'System status',
  statusOk: 'All services are running',
  statusDegraded: 'Some services are unavailable',
  statusDown: 'The server cannot be reached',
  statusChecking: 'Checking the services…',
  statusServers: 'Data sources (MCP servers)',
  server_osm: 'OpenStreetMap – mapped facilities',
  server_pcbs: 'PCBS – statistics',
  server_docs: 'Rules documents – search',
  server_arcgis: 'GeoMOLG – land use',
  serverDatabase: 'PostGIS database',
  statusValue_ok: 'Running',
  statusValue_disabled: 'Switched off',
  statusValue_error: 'Error',
  statusModels: 'Language model (Groq)',
  statusModel: 'Main: {model}',
  statusFallback: 'Fallback: {model}',
  statusCheckedAt: 'Checked at {time}',
  statusCheckNow: 'Check now',

  // banners and error messages
  offlineTitle: 'The PalGIS server cannot be reached',
  offlineBody: 'Check that the app is running (docker compose up). The page tries again automatically.',
  databaseDownTitle: 'The spatial database is not available',
  databaseDownBody: 'Maps and distances need PostGIS. Start it with: docker compose up -d db',
  retry: 'Try again',
  errorOffline: 'Cannot reach the server. Check your connection and that the app is running.',
  errorTimeout: 'The request took too long and was stopped. Please try again.',
  errorStopped: 'Stopped waiting for the answer.',
  errorRateLimit: 'Too many requests right now. Please wait a minute and try again.',
  errorUnavailable: 'A service is unavailable: {detail}',
  errorServer: 'The server could not complete the request: {detail}',
  regionErrorTitle: 'This part of the page could not be shown.',
  crashTitle: 'Something went wrong while showing the page.',
  crashReload: 'Reload the page',

  // ---------------------------------------------------------------- OLD components (until Phases 3–5)
  // sidebar
  chooseLocality: 'Choose a locality',
  radius: 'Radius around the chosen point: {r} m',
  showOnMap: 'Facility types on the map',
  makeReport: '📄 Report',
  clearSession: '🗑️ Clear the conversation',
  servers: 'Server status',
  model: 'Model: {model} (fallback: {fallback})',
  credits: '© OpenStreetMap contributors · PCBS · GeoMOLG',
  chooseLocalityFirst: 'Choose a locality first (from the list or in a question) to prepare the report.',
  buildingReport: 'Preparing the report…',

  // chat
  chat: '💬 Conversation',
  chatIntro: 'Ask about population, facilities or building rules. Examples:',
  placeholder: 'Type your question here…',
  send: 'Send',
  thinking: 'Analysing the question and calling the tools…',
  studyArea: '📍 Study area: {name} — {source}',
  sources: '📚 Sources',
  page: 'page {p}',
  article: 'article {a}',
  openDocument: 'Open the document',
  loadingPage: 'Loading the page…',
  howTitle: 'How did we get this result?',
  callsSeconds: '{n} tool calls · {s} s',
  showReport: '📄 Show the report',
  logTime: 'Time',
  logServer: 'Server',
  logTool: 'Tool',
  logInputs: 'Inputs',
  logResult: 'Short result',
  logDuration: 'Duration (s)',

  // study area
  sourceClick: 'map click',
  sourceDrawn: 'drawn on the map',
  sourceApproximate: 'approximate 2 km circle around the locality centre (PCBS)',
  approximateBoundary: ' (approximate boundary)',

  // map
  map: '🗺️ Map',
  mapHint: 'Click the map to choose a point, or draw an area with the drawing tool.',
  legend: 'Legend',
  legendArea: 'Study area',
  legendServed: 'Within the service distance',
  legendGap: 'Coverage gap (farther than the distance)',
  legendPoint: 'Chosen point',
  legendNote: 'Facilities mapped in OpenStreetMap; the data may be incomplete',
  unnamed: 'Unnamed',
  distance: 'Distance: {d} m',
  updatingArea: 'Updating the study area…',

  // tables
  facilitiesIn: 'Mapped {type} in {area}',
  facilitiesAll: 'Mapped facilities in {area}',
  nearest: 'Nearest {type}',
  gapTitle: 'Coverage gap – {type} ({d} m)',
  ratesTitle: 'Mapped facilities per 1,000 residents',
  statsTitle: 'PCBS figures used',
  downloadCsv: '⬇️ Download the table (CSV)',
  colName: 'Name',
  colType: 'Type',
  colSubtype: 'Category',
  colDistance: 'Distance (m)',
  colIndicator: 'Indicator',
  colValue: 'Value',
  colLocality: 'Locality',
  colCount: 'Mapped count',
  colPopulation: 'Population',
  colPopulationYear: 'Population year',
  colPer1000: 'Per 1,000 residents',
  colUnit: 'Unit',
  colYear: 'Year',
  colDataType: 'Data type',
  colSource: 'Source',
  gap_area_dunams: 'Study area (dunams)',
  gap_gap_dunams: 'Area farther than {d} m (dunams)',
  gap_gap_percent: 'Gap as % of the area',
  gap_facilities_inside: 'Mapped facilities inside the area',
  gap_facilities_used: 'Mapped facilities used (inside and around the area)',
  ind_get_population: 'Population',
  ind_population_change: 'Population change',
  ind_get_census_indicator: 'Census 2017 indicator',
  ind_get_enrolment: 'Basic-stage students',
  dt_census: 'census',
  dt_projection: 'projection',
  dt_administrative: 'administrative',

  // charts
  chartPopulation: 'Population trend – {area}',
  chartChange: 'Population change {year} (%)',
  axisYear: 'Year',
  axisPopulation: 'Population',
  axisPercent: 'Change %',

  // report page
  reportNone:
    'No report yet. Choose a locality and press “Report” in the sidebar, or ask: “Give me a report on Ramallah.”',
  reportDownload: '⬇️ Download the report (HTML)',
  reportPrint: '🖨️ Print / save as PDF',

  // documents page
  docsTitle: 'Indexed documents (regulations and instructions)',
  docsIntro: 'The assistant answers rules questions ONLY from these documents, with the document title and page.',
  docsNone: 'No documents are indexed yet. Run: python -m scripts.download_documents',
  indexReport: 'Indexing report',
  colTitle: 'Title',
  colIssuer: 'Issuer',
  colDocType: 'Type',
  colScope: 'Scope',
  colPages: 'Pages',
  colFile: 'File',
  colPassages: 'Passages',
  colScanned: 'Scanned pages',
  colStatus: 'Status',
}

/** The shape every language must have: the same keys as `en`, each a string. */
export type Dictionary = Record<keyof typeof en, string>
