"""Why each step was done: a plain step name and a fixed reason, in Arabic and English.

The tool log («كيف حصلنا على هذه النتيجة؟») shows every step. The model also gives its own reason for each
tool it calls (the optional `reason` argument, see agent/agent.py with_reason); the sentences below are
used for the steps inside a tool and whenever the model gave no reason.

Every step name that can appear in the log must be here (agent/tests/test_reasons.py checks it).
Keys are the names used in S.log.add / log(...) in agent/tools.py, and the MCP tool names.
"""

REASONS = {
    "spatial_associations": {
        "step_ar": "تحليل الارتباط المكاني", "step_en": "Analyze spatial associations",
        "ar": "لاكتشاف فئات الأنشطة المسجّلة التي تتواجد معاً واستكشاف مناطق تطابق هذه الأنماط.",
        "en": "To find mapped categories that occur together and explore areas matching those patterns."},
    "site_finder": {
        "step_ar": "ترتيب أفضل المناطق لفتح النشاط", "step_en": "Rank the best areas for the business",
        "ar": "لترتيب المناطق التي تطابق قواعد الارتباط ولا يوجد فيها النشاط بعد، حسب البعد عن المنافسين والطرق "
              "الرئيسية والمخطط الهيكلي وكثافة المباني.",
        "en": "To rank the areas that match the association rules and do not have the business yet, by distance "
              "to competitors and main roads, master-plan zoning and building density."},
    # ---- PCBS (official statistics)
    "find_locality": {
        "step_ar": "البحث عن التجمع في قائمة الجهاز المركزي للإحصاء", "step_en": "Find the locality in the PCBS list",
        "ar": "لمعرفة رمز التجمع ومحافظته وموقعه، فكل الأرقام الأخرى تُطلب بهذا الرمز.",
        "en": "To get the locality's PCBS code, governorate and location: every other figure is looked up by this code."},
    "get_population": {
        "step_ar": "عدد السكان من الجهاز المركزي للإحصاء", "step_en": "Population from PCBS",
        "ar": "لأن السؤال يحتاج عدد السكان الرسمي (إسقاط منتصف العام).",
        "en": "The question needs the official population figure (mid-year projection)."},
    "get_population (all years)": {
        "step_ar": "عدد السكان لكل السنوات", "step_en": "Population for every year",
        "ar": "لرسم تطور عدد السكان في التقرير.", "en": "To draw the population trend in the report."},
    "population_change": {
        "step_ar": "حساب التغير في عدد السكان", "step_en": "Population change",
        "ar": "لمقارنة عدد السكان بين سنتين وحساب الفرق والنسبة من بيانات الجهاز.",
        "en": "To compare the population between two years and get the change and % from PCBS data."},
    "get_census_indicator": {
        "step_ar": "مؤشر من تعداد 2017", "step_en": "Indicator from the 2017 census",
        "ar": "لأن السؤال عن مؤشر من التعداد (مثل الفئات العمرية).",
        "en": "The question asks for a census indicator (such as age groups)."},
    "get_enrolment": {
        "step_ar": "عدد طلبة المرحلة الأساسية", "step_en": "Basic-stage students",
        "ar": "لأن السؤال عن الطلبة، وهذا الرقم منشور على مستوى المحافظة.",
        "en": "The question is about students; this figure is published per governorate."},
    "list_layers": {
        "step_ar": "قائمة البيانات المتوفرة", "step_en": "List the available data",
        "ar": "لمعرفة ما إذا كانت الطبقة المطلوبة موجودة قبل الإجابة.",
        "en": "To check whether the requested layer exists before answering."},
    # ---- OpenStreetMap
    "search_category": {
        "step_ar": "جلب المرافق من OpenStreetMap", "step_en": "Get facilities from OpenStreetMap",
        "ar": "لمعرفة المرافق المسجّلة على الخريطة في المنطقة.",
        "en": "To get the facilities mapped in the area."},
    "search_category (+overpass)": {
        "step_ar": "جلب المرافق من OpenStreetMap", "step_en": "Get facilities from OpenStreetMap",
        "ar": "لمعرفة المرافق المسجّلة على الخريطة في المنطقة وحولها (نقاط ومساحات).",
        "en": "To get the facilities mapped in and around the area (points and areas)."},
    "overpass roads": {
        "step_ar": "تحميل الطرق من OpenStreetMap", "step_en": "Load the roads from OpenStreetMap",
        "ar": "للحصول على شبكة الطرق المسجّلة التي يُقاس عليها الطول أو يُحسب عليها المسار.",
        "en": "To get the mapped road network used to measure lengths or find the route."},
    "overpass buildings": {
        "step_ar": "تحميل المباني من OpenStreetMap", "step_en": "Load the buildings from OpenStreetMap",
        "ar": "للحصول على حدود المباني المسجّلة لعدّها وقياس مساحتها.",
        "en": "To get the mapped building outlines to count them and measure their area."},
    "geocode_address": {
        "step_ar": "تحديد موقع المكان بالاسم", "step_en": "Find the place by its name",
        "ar": "لتحويل اسم المكان في السؤال إلى نقطة على الخريطة.",
        "en": "To turn the place name in the question into a point on the map."},
    "geocode (Nominatim)": {
        "step_ar": "تحديد موقع المكان (بحث ثانٍ)", "step_en": "Find the place (second search)",
        "ar": "لأن البحث الأول لم يجد المكان داخل فلسطين، فبحثنا مرة ثانية.",
        "en": "The first search did not find the place in Palestine, so we searched again."},
    # ---- geometry (PostGIS) and routing (pgRouting)
    "get_locality_boundary": {
        "step_ar": "حدود التجمع", "step_en": "Locality boundary",
        "ar": "لمعرفة حدود التجمع، فالعدّ والقياس يتمّان داخلها فقط.",
        "en": "To get the locality's outline: counting and measuring are done inside it only."},
    "coverage_gap": {
        "step_ar": "حساب المناطق البعيدة عن الخدمة", "step_en": "Find the areas far from the service",
        "ar": "لحساب المناطق التي تبعد أكثر من المسافة المحددة عن أقرب مرفق (في PostGIS).",
        "en": "To find the areas farther than the set distance from the nearest facility (in PostGIS)."},
    "built_up": {
        "step_ar": "قياس المباني والطرق", "step_en": "Measure buildings and roads",
        "ar": "لعدّ المباني وقياس مساحتها وطول الطرق داخل المنطقة (في PostGIS).",
        "en": "To count buildings and measure their area and the road length in the area (in PostGIS)."},
    "buildings_near_road": {
        "step_ar": "المباني القريبة من الطريق", "step_en": "Buildings near the road",
        "ar": "لعدّ المباني الواقعة ضمن المسافة المطلوبة من الطريق (في PostGIS).",
        "en": "To count the buildings within the requested distance of the road (in PostGIS)."},
    "pgr_dijkstra (fastest_route)": {
        "step_ar": "حساب أسرع طريق بالسيارة", "step_en": "Find the fastest driving route",
        "ar": "لإيجاد المسار الأقل زمناً على الطرق المسجّلة (زمن تقديري).",
        "en": "To find the quickest path on the mapped roads (estimated time)."},
    "build_network (background)": {
        "step_ar": "تجهيز شبكة الطرق", "step_en": "Prepare the road network",
        "ar": "شبكة الطرق لهذه المنطقة غير جاهزة بعد، فبدأ تجهيزها في الخلفية.",
        "en": "The road network for this area is not ready yet, so it is being prepared in the background."},
    # ---- other MCP servers
    "search_documents": {
        "step_ar": "البحث في الأنظمة والتعليمات", "step_en": "Search the regulations",
        "ar": "لأن الإجابة عن الأنظمة يجب أن تأتي من نصوص الوثائق الرسمية مع ذكر المصدر.",
        "en": "Answers about rules must come from the official documents, with the source."},
    "list_documents": {
        "step_ar": "قائمة الوثائق", "step_en": "List the documents",
        "ar": "لمعرفة الوثائق المتوفرة للبحث.", "en": "To see which documents can be searched."},
    "get_passage": {
        "step_ar": "قراءة فقرة من وثيقة", "step_en": "Read a document passage",
        "ar": "لعرض النص الكامل للفقرة المذكورة.", "en": "To show the full text of the cited passage."},
    # ---- GeoMOLG (official layers of the Ministry of Local Government)
    "geomolg_at_point": {
        "step_ar": "بيانات وزارة الحكم المحلي (جيومولج) عند النقطة",
        "step_en": "Ministry of Local Government data (GeoMOLG) at the point",
        "ar": "لأن OpenStreetMap لا يحتوي على تصنيف الأرض في المخطط الهيكلي وأحكام البناء ومناطق أ/ب/ج؛ "
              "هذه بيانات رسمية من جيومولج.",
        "en": "OpenStreetMap has no master-plan zones, building rules or Areas A/B/C; these are official "
              "GeoMOLG data."},
    "list_geomolg_layers": {
        "step_ar": "قائمة طبقات جيومولج", "step_en": "List the GeoMOLG layers",
        "ar": "لمعرفة طبقات وزارة الحكم المحلي المتوفرة.", "en": "To see which Ministry of Local Government layers exist."},
    "query features (GeoMOLG)": {
        "step_ar": "تنزيل طبقة رسمية من جيومولج", "step_en": "Download an official layer from GeoMOLG",
        "ar": "لأن السؤال يحتاج بيانات لا يوفرها OpenStreetMap (أو لم يُسجَّل فيه شيء هنا)، فطُلبت الطبقة الرسمية "
              "من وزارة الحكم المحلي.",
        "en": "The question needs data OpenStreetMap does not have (or it has nothing mapped here), so the "
              "official Ministry of Local Government layer was used."},
    "summarise_layer": {
        "step_ar": "حساب المساحات والنسب لكل تصنيف", "step_en": "Areas and % per class",
        "ar": "لقص الطبقة بحدود منطقة الدراسة وحساب المساحة بالدونم والنسبة لكل تصنيف (PostGIS).",
        "en": "To cut the layer to the study area and measure dunams and % per class (PostGIS)."},
    # ---- saved results (agent/answer_cache.py, agent/step_cache.py)
    "answer_cache (hit)": {
        "step_ar": "استخدام نتيجة محفوظة", "step_en": "Use a saved result",
        "ar": "سُئل هذا السؤال (أو سؤال بنفس المعنى) من قبل، فاستُخدمت النتيجة المحفوظة بدل إعادة الخطوات.",
        "en": "This question (or one with the same meaning) was asked before, so the saved result was used "
              "instead of repeating the steps."},
    "saved step": {
        "step_ar": "حساب محفوظ", "step_en": "Saved calculation",
        "ar": "هذا الحساب أُجري من قبل على البيانات نفسها، فاستُخدمت نتيجته المحفوظة.",
        "en": "This calculation was done before on the same data, so its saved result was used."},
}

UNKNOWN = {"step_ar": "", "step_en": "", "ar": "خطوة لازمة للإجابة عن السؤال.",
           "en": "A step needed to answer the question."}


def reason_for(step: str) -> dict:
    """{"step_ar", "step_en", "ar", "en"} for a logged step name ("saved step: coverage_gap" -> "saved step")."""
    return REASONS.get(step) or REASONS.get(step.split(":")[0]) or UNKNOWN
