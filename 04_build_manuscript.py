"""04_build_manuscript.py  Builds the Word manuscript from out/results.json, out/results_mortality_periods.json,
out/table1.csv, out/table2.csv and out/figure1.png. All numbers in text and tables are read from these files.
Format: Times New Roman 12 pt, black text, no headers, footers or footnotes, three-line tables."""
import json
import re
import pandas as pd
from docx import Document
from docx.shared import Pt, Inches, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

R = json.load(open("../out/results.json"))
M = json.load(open("../out/results_mortality_periods.json"))
T1 = pd.read_csv("../out/table1.csv", keep_default_na=False)
T2 = pd.read_csv("../out/table2.csv")
BLACK = RGBColor(0, 0, 0)


# ------------------------------------------------------------------ number helpers
def f2(x):
    return f"{x:.2f}"


def ci(v):
    return f"{f2(v[0])}, 95% CI {f2(v[1])} to {f2(v[2])}"


def cis(v):
    return ci(v)


def cab(v):  # abstract short form after first definition
    return f"{f2(v[0])}, {f2(v[1])} to {f2(v[2])}"


def pf(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}" if p < 0.01 else f"{p:.2f}"


def pct(x):
    return f"{x:.1f}"


def n(x):
    return f"{int(x):,}"


t3, idx, t4, S = R["t3"], R["index"], R["t4"], R["sens"]
EXP = ["mobile", "internet12", "tv", "radio_hh"]
t2 = T2.set_index("outcome")
allw = T1[T1.group == "All women"].iloc[0]


def t1v(group, level, col):
    return T1[(T1.group == group) & (T1.level == level)][col].iloc[0]


# ------------------------------------------------------------------ references (numbered by first citation)
REFS = {
    "ndhs": "Federal Ministry of Health and Social Welfare of Nigeria, National Population Commission, ICF. Nigeria Demographic and Health Survey 2024. Abuja, Nigeria, and Rockville, Maryland, USA: FMoHSW, NPC and ICF; 2025. Available from: https://dhsprogram.com/publications/publication-FR395-DHS-Final-Reports.cfm",
    "rotondi": "Rotondi V, Kashyap R, Pesando LM, Spinelli S, Billari FC. Leveraging mobile phones to attain sustainable development. Proc Natl Acad Sci U S A. 2020;117(24):13413-13420. https://doi.org/10.1073/pnas.1909326117",
    "jennings": "Jennings L, Omoni A, Akerele A, Ibrahim Y, Ekanem E. Disparities in mobile phone access and maternal health service utilization in Nigeria: a population-based survey. Int J Med Inform. 2015;84(5):341-348. Available from: https://pubmed.ncbi.nlm.nih.gov/25737460/",
    "fatema": "Fatema K, Lariscy JT. Mass media exposure and maternal healthcare utilization in South Asia. SSM Popul Health. 2020;11:100614. https://doi.org/10.1016/j.ssmph.2020.100614",
    "jejaw": "Jejaw M, Demissie KA, Teshale G, Geberu DM, Tiruneh MG, Hagos A, et al. Estimated effect of media use on mothers' vaccination of their children in Sub-Saharan Africa: a quasi-experimental propensity score matching analysis using DHS data. BMC Public Health. 2025;25:2018. https://doi.org/10.1186/s12889-025-23258-2",
    "gsma": "GSMA. The Mobile Gender Gap Report 2025. London: GSMA; 2025. Available from: https://www.gsma.com/gender-gap-2025/",
    "who": "World Health Organization. WHO recommendations on antenatal care for a positive pregnancy experience. Geneva: WHO; 2016. Available from: https://www.who.int/publications/i/item/9789241549912",
    "croft": "Croft TN, Allen CK, Zachary BW, et al. Guide to DHS Statistics, DHS-8. Rockville, Maryland, USA: ICF; 2023. Available from: https://dhsprogram.com/Data/Guide-to-DHS-Statistics/Guide_to_DHS_Statistics_DHS-8.htm",
    "rutstein": "Rutstein SO, Johnson K. The DHS Wealth Index. DHS Comparative Reports No. 6. Calverton, Maryland, USA: ORC Macro; 2004. Available from: https://dhsprogram.com/publications/publication-CR6-Comparative-Reports.cfm",
    "evalue": "VanderWeele TJ, Ding P. Sensitivity analysis in observational research: introducing the E-value. Ann Intern Med. 2017;167(4):268-274. https://doi.org/10.7326/M16-2607",
    "pullum": "Pullum TW, Becker S. Evidence of omission and displacement in DHS birth histories. DHS Methodological Reports No. 11. Rockville, Maryland, USA: ICF International; 2014. Available from: https://www.dhsprogram.com/publications/publication-MR11-Methodological-Reports.cfm",
    "kruk": "Kruk ME, Gage AD, Joseph NT, Danaei G, Garcia-Saiso S, Salomon JA. Mortality due to low-quality health systems in the universal health coverage era: a systematic analysis of amenable deaths in 137 countries. Lancet. 2018;392(10160):2203-2212. https://doi.org/10.1016/S0140-6736(18)31668-4",
}
ORDER = []


def cite(text):
    def rep(m):
        keys = m.group(1).split(",")
        nums = []
        for k in keys:
            k = k.strip()
            if k not in ORDER:
                ORDER.append(k)
            nums.append(ORDER.index(k) + 1)
        nums = sorted(nums)
        # compress consecutive runs
        out, i = [], 0
        while i < len(nums):
            j = i
            while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
                j += 1
            out.append(str(nums[i]) if i == j else (f"{nums[i]},{nums[j]}" if j == i + 1 else f"{nums[i]}-{nums[j]}"))
            i = j + 1
        return "[" + ",".join(out) + "]"
    return re.sub(r"\[@([a-z,\s]+)\]", rep, text)


# ------------------------------------------------------------------ document setup
doc = Document()
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Inches(1))


def set_style_font(style, size=12, bold=None):
    style.font.name = "Times New Roman"
    style.font.size = Pt(size)
    style.font.color.rgb = BLACK
    if bold is not None:
        style.font.bold = bold
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(a), "Times New Roman")
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(a)) is not None:
            del rfonts.attrib[qn(a)]


normal = doc.styles["Normal"]
set_style_font(normal)
normal.paragraph_format.space_after = Pt(6)
normal.paragraph_format.line_spacing = 1.15
for lvl in (1, 2):
    st = doc.styles[f"Heading {lvl}"]
    set_style_font(st, 12, True)
    st.font.italic = (lvl == 2)
    st.paragraph_format.space_before = Pt(12 if lvl == 1 else 8)
    st.paragraph_format.space_after = Pt(6)
    st.paragraph_format.keep_with_next = True
    st.paragraph_format.line_spacing = 1.15
set_style_font(doc.styles["Title"], 12, True)


def para(text, bold_lead=None, align=WD_ALIGN_PARAGRAPH.JUSTIFY, italic=False, keep=False, space_after=6):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    if keep:
        p.paragraph_format.keep_with_next = True
    if bold_lead:
        r = p.add_run(bold_lead)
        r.bold = True
    r = p.add_run(cite(text))
    r.italic = italic
    return p


def h1(t):
    doc.add_heading(t, level=1)


def h2(t):
    doc.add_heading(t, level=2)


# ------------------------------------------------------------------ table helpers (three-line format)
def set_cell_border(cell, **kw):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.append(borders)
    for edge, val in kw.items():
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), val)
        el.set(qn("w:sz"), "8")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)


def clear_table_borders(table):
    tblPr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "nil")
        b.append(el)
    tblPr.append(b)


def cell_text(cell, lines, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, italic=False):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    if isinstance(lines, str):
        lines = [lines]
    for i, ln in enumerate(lines):
        r = p.add_run(ln)
        r.bold = bold
        r.italic = italic
        r.font.size = Pt(12)
        r.font.name = "Times New Roman"
        r.font.color.rgb = BLACK
        if i < len(lines) - 1:
            r.add_break()
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def make_table(header_rows, body, widths, first_col_left=True, group_rows=()):
    """header_rows: list of lists (None = merged with left). body: list of lists of str or list-of-lines.
    group_rows: indices in body that are group labels spanning all columns."""
    ncol = len(widths)
    nh = len(header_rows)
    tab = doc.add_table(rows=nh + len(body), cols=ncol)
    tab.alignment = WD_TABLE_ALIGNMENT.CENTER
    tab.autofit = False
    clear_table_borders(tab)
    for j, w in enumerate(widths):
        tab.columns[j].width = w
    for r in tab.rows:
        for j, c in enumerate(r.cells):
            c.width = widths[j]
    tblW = tab._tbl.tblPr.find(qn("w:tblW"))
    if tblW is None:
        tblW = OxmlElement("w:tblW"); tab._tbl.tblPr.append(tblW)
    tblW.set(qn("w:w"), str(int(sum(w for w in widths) / 635))); tblW.set(qn("w:type"), "dxa")
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tab._tbl.tblPr.append(lay)
    # header
    for i, hr in enumerate(header_rows):
        j = 0
        while j < ncol:
            v = hr[j]
            k = j
            while k + 1 < ncol and hr[k + 1] is None:
                k += 1
            cell = tab.cell(i, j)
            if k > j:
                cell = cell.merge(tab.cell(i, k))
            cell_text(cell, v or "", bold=True, align=WD_ALIGN_PARAGRAPH.LEFT if (j == 0 and first_col_left) else WD_ALIGN_PARAGRAPH.CENTER)
            j = k + 1
    # body
    for i, row in enumerate(body):
        ri = nh + i
        if i in group_rows:
            cell = tab.cell(ri, 0).merge(tab.cell(ri, ncol - 1))
            cell_text(cell, row[0], bold=True, align=WD_ALIGN_PARAGRAPH.LEFT)
            continue
        for j, v in enumerate(row):
            cell_text(tab.cell(ri, j), v, align=WD_ALIGN_PARAGRAPH.LEFT if (j == 0 and first_col_left) else WD_ALIGN_PARAGRAPH.CENTER)
    # three-line borders: top of table, bottom of header, bottom of table; partial rule under spanning header cells
    for c in tab.rows[0].cells:
        set_cell_border(c, top="single")
    for c in tab.rows[nh - 1].cells:
        set_cell_border(c, bottom="single")
    if nh > 1:
        for j, v in enumerate(header_rows[0]):
            if v and j + 1 < ncol and header_rows[0][j + 1] is None:
                set_cell_border(tab.cell(0, j), bottom="single")
    for c in tab.rows[-1].cells:
        set_cell_border(c, bottom="single")
    # repeat header rows and keep rows unsplit
    for i in range(nh):
        trPr = tab.rows[i]._tr.get_or_add_trPr()
        el = OxmlElement("w:tblHeader")
        trPr.append(el)
    for ri, r in enumerate(tab.rows):
        trPr = r._tr.get_or_add_trPr()
        el = OxmlElement("w:cantSplit")
        trPr.append(el)
        if ri < min(len(tab.rows) - 1, 6):
            for c in r.cells:
                for pp in c.paragraphs:
                    pp.paragraph_format.keep_with_next = True
    return tab


def caption(label, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(label + " ")
    r.bold = True
    p.add_run(text)


def table_note(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.line_spacing = 1.0
    p.add_run(text)


# ================================================================== CONTENT
mob, inet, tvp, rad = allw.mobile, allw.internet12, allw.tv, allw.radio_hh
idist = R["index_dist_women"]

title = ("Household digital inclusion, maternal and child health service use, and child survival in Nigeria: "
         "evidence from the 2024 Demographic and Health Survey")
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run(title)
r.bold = True

# ------------------------------------------------------------------ Abstract
h1("Abstract")
abstract = [
    ("Background: ", "Links between digital and broadcast media access and maternal and child health in Nigeria are unclear."),
    ("Methods: ", f"We analysed {n(t3['u5']['n'])} births to {n(R['n_women'])} women in the 2024 Nigeria Demographic and Health Survey. "
                  "Exposures were women's mobile phone ownership and internet use and household television and radio, singly and as a count index. "
                  "Outcomes covered antenatal care, delivery care, vaccination and under-five survival. "
                  "Survey-weighted logistic and Cox models adjusted for socioeconomic, demographic and state factors."),
    ("Results: ", f"Mobile phone ownership was associated with four or more antenatal visits (adjusted odds ratio [AOR] {ci(t3['anc4']['mobile'])}). "
                  f"Internet use was associated with facility delivery (AOR {cab(t3['facility']['internet12'])}) and lower zero-dose odds (AOR {cab(t3['zero_dose']['internet12'])}). "
                  f"Each additional asset was associated with {round((idx['anc4'][0]-1)*100)}% higher odds of four or more visits and {round((idx['facility'][0]-1)*100)}% higher odds of facility delivery. "
                  "Television and radio were not independently associated with services. "
                  "Digital assets were linked to higher recorded neonatal, but not post-neonatal, mortality, suggesting differential reporting and selective facility use."),
    ("Conclusion: ", "Women's personal digital access, more than broadcast media, tracks maternal and child service use in Nigeria. "
                     "Closing the gender digital gap may widen programme reach, but survival gains need quality care."),
]
abs_words = sum(len((a + b).split()) for a, b in abstract)
for lead, txt in abstract:
    para(txt, bold_lead=lead)
para("Mobile phone; Internet; Mass media; Antenatal care; Facility delivery; Immunisation; Child mortality; Nigeria", bold_lead="Keywords: ", align=WD_ALIGN_PARAGRAPH.LEFT)

# ------------------------------------------------------------------ Introduction
h1("1. Introduction")
para("Nigeria carries one of the largest burdens of maternal, newborn and child deaths in the world. "
     "The 2024 Nigeria Demographic and Health Survey (NDHS) estimated under-five mortality at 110 deaths per 1,000 live births and neonatal mortality at 41 per 1,000, "
     "while only about half of women made four or more antenatal care (ANC) visits, 43% of births took place in a health facility, and 39% of children aged 12 to 23 months had received all basic vaccines [@ndhs]. "
     "These gaps sit alongside a fast change in how Nigerian households receive information. "
     "In the same survey, 62% of women owned a mobile phone and about one in four had used the internet in the previous year [@ndhs].")
para("Access to information and communication technology may shape the use of maternal and child health services through several routes. "
     "Phones and the internet allow women to receive reminders, health messages and advice, to contact health workers and transport, and to compare providers. "
     "Television and radio carry public health campaigns to people who cannot read. "
     "Cross-national work has linked wider mobile phone access to lower maternal and child mortality and found that women who own a phone are better informed about reproductive health services [@rotondi]. "
     "In Nigeria, women without mobile phone access had lower odds of ANC use and skilled delivery than phone users [@jennings], "
     "and studies elsewhere have tied mass media exposure to greater use of maternal care [@fatema] and higher childhood vaccination [@jejaw]. "
     "Digital access is unevenly spread, however. Women in low- and middle-income countries remain less likely than men to use mobile internet [@gsma], "
     "so the women with the greatest health needs may be those least reached by digital health programmes.")
para("Three gaps remain. First, many studies treat media exposure as a single construct and do not separate a woman's personal digital access (her own phone and internet use) from household broadcast media. "
     "Second, few examine the whole continuum of care, from pregnancy through delivery and immunisation to survival, in one framework, which makes it hard to see where digital access matters most. "
     "Third, the 2024 NDHS, the most recent nationally representative source, has not to our knowledge been used for this question.")
para("This study used the 2024 NDHS to (i) describe the distribution of four digital and media assets among women with a recent birth, "
     "(ii) estimate the independent association of each asset with ANC, delivery care, vaccination and child survival, "
     "(iii) test whether a cumulative digital inclusion index shows a graded relationship with these outcomes, and "
     "(iv) assess whether associations differ between urban and rural areas and how sensitive they are to analytic choices.")

# ------------------------------------------------------------------ Methods
h1("2. Methods")
h2("2.1 Data source and study population")
para("We used the births recode of the 2024 NDHS, a nationally representative household survey conducted from December 2023 to May 2024 by the National Population Commission with technical support from ICF [@ndhs]. "
     "The survey used a stratified two-stage cluster design, with enumeration areas selected in the first stage and households in the second, stratified by state and urban or rural residence. "
     f"The file contained {n(27783)} live births in the five years before the survey to {n(18399)} women aged 15 to 49 years, drawn from 1,375 clusters in 74 strata. "
     "Outcome-specific samples followed the DHS-8 definitions [@croft]: the most recent live birth in the three years before the survey for ANC, all live births in that period for delivery care, "
     "living children aged 12 to 23 months for vaccination, and all births in the five years before the survey for survival.")
h2("2.2 Exposures")
para("Four binary exposures were defined: the woman owns a mobile phone; the woman used the internet in the 12 months before the survey; the household owns a television; and the household owns a radio. "
     "Women who had used the internet only before the last 12 months were classed as non-users, and this choice was tested in a sensitivity analysis. "
     "A digital inclusion index was built as the count of the four assets (0 to 4). "
     "Household assets were missing for women who were not usual (de jure) residents of the household.")
h2("2.3 Outcomes")
para("Maternal care outcomes were four or more ANC visits; a first ANC visit in the first trimester (before the fourth month of pregnancy); delivery in a public, private or faith-based health facility; and skilled birth attendance by a doctor or nurse/midwife. "
     "Births at home, at a pharmacy or patent medicine vendor, or in other places were classed as non-facility births. "
     "Child outcomes were full basic vaccination (BCG, three doses of DPT-containing vaccine, three doses of polio vaccine excluding the birth dose, and the first dose of measles vaccine) and zero-dose status (no dose of DPT-containing vaccine), "
     "using either the vaccination card or the mother's report. "
     "Following DHS practice, responses of \"don't know\" were counted as not vaccinated and an unknown number of ANC visits as fewer than four [@croft]. "
     "Survival outcomes were death before age five, death in the first month (neonatal), and death between one and 59 months (post-neonatal).")
h2("2.4 Covariates")
para("Covariates were chosen as plausible common causes of digital access and health outcomes: maternal age (15 to 19, 20 to 34, 35 to 49 years), education (none, primary, secondary, higher), household wealth quintile, urban or rural residence, "
     "state of residence (36 states and the Federal Capital Territory), religion, union status, current employment, health insurance, and whether distance to a health facility was a big problem. "
     "Parity was added for ANC outcomes; birth order and multiple birth for delivery outcomes; birth order, sex and age in months for vaccination; and birth order, sex, multiple birth and a preceding birth interval under 24 months for survival. "
     "Factors that probably lie on the pathway between digital access and the outcomes, such as ANC attendance in the delivery models, were not adjusted for.")
h2("2.5 Data preparation")
para("All cleaning and analysis were done in Python 3.13 (pandas 2.3, statsmodels 0.15, lifelines 0.30, SciPy 1.18, matplotlib 3.11) using scripted, version-recorded steps. "
     "Record identifiers were checked for duplicates, child survival status was checked against the derived mortality indicators (full agreement), and no child had an age at death greater than the months since birth. "
     "Sample weights were computed as v005 divided by 1,000,000. Survival time was age at death in months for children who died and months since birth for living children, plus half a month so that deaths in the first month had a positive duration. "
     f"Exposure or covariate data were missing for {n(27783 - t3['u5']['n'])} births ({(27783 - t3['u5']['n'])/27783*100:.1f}%), all because household assets were not recorded for non-de jure residents, and complete-case analysis was used. "
     "As a check on coding, weighted prevalence of the main outcomes was compared with the published survey report.")
h2("2.6 Statistical analysis")
para("Weighted percentages described the distribution of exposures by background characteristics and of outcomes by exposure status, with differences tested by design-adjusted Wald tests. "
     "For each binary outcome we fitted a weighted logistic regression that included all four exposures together with the covariates, so each odds ratio reflects one asset with the others held constant. "
     "Variances were estimated by Taylor series linearisation for a stratified design with primary sampling units treated as sampled with replacement; "
     f"all clusters were retained when analysing subpopulations, and inference used {R['design_df']:,} design degrees of freedom (1,375 clusters minus 74 strata). "
     "We wrote the variance estimator in Python and checked it against cluster-adjusted sandwich standard errors from statsmodels. "
     "We chose this design-based approach over multilevel models because the aim was to estimate population-average associations for Nigeria as a whole.")
para("Under-five and post-neonatal survival were modelled with weighted Cox proportional hazards models with age as the time scale, censoring at interview, and sandwich variance clustered on the primary sampling unit. "
     "The post-neonatal model used delayed entry at one month. Neonatal death was modelled with survey logistic regression among births at least one month before interview. "
     "The proportional hazards assumption was checked with scaled Schoenfeld residuals. Collinearity among exposures was checked with variance inflation factors.")
para("The digital inclusion index was entered first as a linear term, giving the odds ratio per additional asset, and then as a categorical term, from which we computed average adjusted predicted prevalences at each index score with delta-method confidence intervals. "
     "Effect modification by residence was assessed with an index-by-residence product term. "
     "To gauge the strength of unmeasured confounding needed to explain away each association we computed E-values, converting odds ratios to approximate risk ratios by their square root when outcome prevalence exceeded 15% [@evalue]. "
     "Two-sided p-values below 0.05 were taken as statistically significant.")
h2("2.7 Sensitivity analyses")
para("We repeated the analyses (a) without adjusting for the wealth index, because the DHS wealth index is built partly from the same household assets [@rutstein]; "
     "(b) with region in place of state fixed effects; (c) defining internet use as ever having used the internet; (d) restricting vaccination to children whose card was seen by the interviewer; "
     "(e) using eight or more ANC contacts, the current WHO recommendation [@who]; and (f) restricting survival analysis to births in the three years before the survey, which are closer in time to when exposures were measured. "
     "Because women report exposures at interview while some births and deaths occurred up to five years earlier, we also examined neonatal and post-neonatal deaths separately and refitted the neonatal model with place of delivery added.")
h2("2.8 Ethical considerations")
para("The NDHS protocol received ethical approval from the ICF Institutional Review Board and the national ethics review body in Nigeria, and all respondents gave informed consent [@ndhs]. "
     "We used anonymised public data obtained with permission from the DHS Program, so no further ethical approval was needed.")

# ------------------------------------------------------------------ Results
h1("3. Results")
h2("3.1 Sample and distribution of digital inclusion")
anc_v = t2.loc["Four or more ANC visits"]
para(f"The analytic samples comprised {n(R['n_women'])} women, {n(t3['anc4']['n'])} most recent births for ANC outcomes, {n(t3['facility']['n'])} births for delivery outcomes, "
     f"{n(t3['full_basic']['n'])} children aged 12 to 23 months for vaccination, and {n(t3['u5']['n'])} births with {n(t3['u5']['deaths'])} deaths for survival. "
     f"Weighted estimates matched the published report closely: {pct(t2.loc['Four or more ANC visits','overall'])}% for four or more ANC visits (report 52%), {pct(t2.loc['Health facility delivery','overall'])}% for facility delivery (43%), "
     f"{pct(t2.loc['Skilled birth attendance','overall'])}% for skilled attendance (46%) and {pct(t2.loc['Full basic vaccination','overall'])}% for full basic vaccination (39%) [@ndhs]. "
     f"Weighted Kaplan-Meier risks of death were {M['km_overall_nn']*1000:.0f} per 1,000 by one month and {M['km_overall_u5']*1000:.0f} per 1,000 by five years.")
para(f"Among women, {pct(mob)}% owned a mobile phone, {pct(inet)}% had used the internet in the past year, {pct(tvp)}% lived in a household with a television and {pct(rad)}% in a household with a radio (Table 1). "
     f"About a quarter ({pct(idist['0'])}%) had none of the four assets and {pct(idist['4'])}% had all four. "
     f"Digital inclusion followed steep social gradients (p<0.001 for every characteristic). Internet use ranged from {pct(t1v('Education','None','internet12'))}% among women with no education to {pct(t1v('Education','Higher','internet12'))}% among those with higher education, "
     f"and from {pct(t1v('Wealth quintile','Poorest','internet12'))}% in the poorest to {pct(t1v('Wealth quintile','Richest','internet12'))}% in the richest quintile. "
     f"Phone ownership was {pct(t1v('Residence','Urban','mobile'))}% in urban and {pct(t1v('Residence','Rural','mobile'))}% in rural areas, and the North East and North West lagged behind southern regions on every asset.")

# Table 1
caption("Table 1.", f"Weighted distribution of women with a live birth in the five years before the survey and weighted percentage with each digital or media asset, by background characteristics, Nigeria 2024 (n = {n(R['n_women'])})")
body, groups = [], []
body.append(["All women", n(allw.n), "100.0", pct(mob), pct(inet), pct(tvp), pct(rad)])
for g in ["Maternal age (years)", "Education", "Wealth quintile", "Residence", "Region", "Religion", "Employment"]:
    groups.append(len(body))
    body.append([g] + [""] * 6)
    for _, rw in T1[T1.group == g].iterrows():
        body.append(["   " + rw.level, n(rw.n), pct(rw.pct), pct(rw.mobile), pct(rw.internet12), pct(rw.tv), pct(rw.radio_hh)])
W = [Inches(1.5), Inches(0.65), Inches(0.85), Inches(0.8), Inches(0.8), Inches(0.95), Inches(0.7)]
make_table([["Characteristic", "n", "Weighted %", "Mobile phone", "Internet use", "Television", "Radio"]], body, W, group_rows=groups)
table_note("Percentages are weighted; n is unweighted. Internet use refers to the 12 months before the survey. All differences across categories had design-adjusted Wald p<0.001.")

h2("3.2 Outcome prevalence by exposure status")
para(f"Every service outcome was more favourable among women with each asset, with higher coverage and lower zero-dose prevalence (Table 2). The largest crude gaps were for internet use: "
     f"{pct(t2.loc['Health facility delivery','internet12_1'])}% of births to internet users took place in a facility compared with {pct(t2.loc['Health facility delivery','internet12_0'])}% among non-users, "
     f"and {pct(t2.loc['Zero-dose (no DPT1)','internet12_1'])}% of internet users' children were zero-dose compared with {pct(t2.loc['Zero-dose (no DPT1)','internet12_0'])}%. "
     f"Crude child mortality was lower where mothers owned a phone, used the internet or had a television, but did not differ by radio ownership (p={pf(t2.loc['Under-five death','p_radio_hh'])}).")
caption("Table 2.", "Weighted percentage with each outcome, overall and by exposure status, Nigeria 2024")
lab2 = [("Four or more ANC visits", "Four or more ANC visits"), ("First ANC visit in first trimester", "ANC in first trimester"),
        ("Health facility delivery", "Facility delivery"), ("Skilled birth attendance", "Skilled birth attendance"),
        ("Full basic vaccination", "Full basic vaccination"), ("Zero-dose (no DPT1)", "Zero-dose (no DPT1)"),
        ("Under-five death", "Child died before interview")]
body = []
for key, lab in lab2:
    rw = t2.loc[key]
    row = [lab, pct(rw.overall)]
    for e in EXP:
        row += [pct(rw[f"{e}_1"]), pct(rw[f"{e}_0"])]
    body.append(row)
W = [Inches(1.55), Inches(0.75)] + [Inches(0.495)] * 8
make_table([["Outcome", "Overall", "Mobile phone", None, "Internet use", None, "Television", None, "Radio", None],
            ["", "", "Yes", "No", "Yes", "No", "Yes", "No", "Yes", "No"]], body, W)
table_note("ANC: antenatal care; DPT1: first dose of diphtheria, tetanus and pertussis-containing vaccine. Yes versus No differences had design-adjusted p<0.001 except radio for child death (p=" + pf(t2.loc['Under-five death', 'p_radio_hh']) + "). Child death is the weighted percentage of births in the five years before the survey that had died, not a life-table rate.")

h2("3.3 Independent associations of each asset")
para(f"After mutual adjustment for the other assets and for covariates, personal digital access remained associated with service use, while household broadcast media did not (Table 3). "
     f"Mobile phone ownership was associated with four or more ANC visits (AOR {ci(t3['anc4']['mobile'])}), first-trimester ANC (AOR {cis(t3['anc_early']['mobile'])}), facility delivery (AOR {cis(t3['facility']['mobile'])}) and skilled attendance (AOR {cis(t3['sba']['mobile'])}). "
     f"Internet use showed the strongest associations with delivery care, with facility delivery (AOR {ci(t3['facility']['internet12'])}) and skilled attendance (AOR {cis(t3['sba']['internet12'])}), "
     f"and was the only asset associated with vaccination, with lower odds of zero-dose status (AOR {ci(t3['zero_dose']['internet12'])}). "
     f"No asset was independently associated with full basic vaccination. Television and radio were not associated with any service outcome after adjustment.")
para(f"For survival, the adjusted hazard of under-five death was higher for children of mothers who owned a phone (AHR {cis(t3['u5']['mobile'])}) and of households with a radio (AHR {cis(t3['u5']['radio_hh'])}). "
     f"This excess was confined to the neonatal period: phone ownership (AOR {cis(M['neonatal_all']['mobile'])}), internet use (AOR {cis(M['neonatal_all']['internet12'])}) and radio (AOR {cis(M['neonatal_all']['radio_hh'])}) were associated with higher odds of recorded neonatal death. "
     f"After the first month no asset was associated with higher mortality, and the direction reversed for television (AHR {cis(M['postneonatal']['tv'])}) and internet use (AHR {cis(M['postneonatal']['internet12'])}, p={pf(M['postneonatal']['internet12'][3])}). "
     f"Among births in the three years before the survey, delivery in a health facility was itself associated with higher odds of recorded neonatal death (AOR {cis(M['neo35_fac']['facility'])}), and adding it to the model changed the phone association only slightly (AOR {f2(M['neo35_nofac']['mobile'][0])} before and {f2(M['neo35_fac']['mobile'][0])} after adjustment).")

caption("Table 3.", "Mutually adjusted associations of each digital and media asset with maternal care, child vaccination and child survival, Nigeria 2024")
rows3 = [("Maternal care", None, None, None),
         ("Four or more ANC visits", "anc4", t3["anc4"], f"{n(t3['anc4']['n'])}"),
         ("ANC in first trimester", "anc_early", t3["anc_early"], f"{n(t3['anc_early']['n'])}"),
         ("Facility delivery", "facility", t3["facility"], f"{n(t3['facility']['n'])}"),
         ("Skilled birth attendance", "sba", t3["sba"], f"{n(t3['sba']['n'])}"),
         ("Child vaccination (12 to 23 months)", None, None, None),
         ("Full basic vaccination", "full_basic", t3["full_basic"], f"{n(t3['full_basic']['n'])}"),
         ("Zero-dose (no DPT1)", "zero_dose", t3["zero_dose"], f"{n(t3['zero_dose']['n'])}"),
         ("Child survival", None, None, None),
         ("Under-five death, AHR", "u5", t3["u5"], f"{n(t3['u5']['n'])}"),
         ("Neonatal death, AOR", "neo", M["neonatal_all"], f"{n(M['neonatal_n_all'][0])}"),
         ("Post-neonatal death, AHR", "pn", M["postneonatal"], f"{n(M['postneonatal_n'][0])}")]
body, groups = [], []
for lab, key, d, nn in rows3:
    if key is None:
        groups.append(len(body))
        body.append([lab] + [""] * 5)
        continue
    row = ["   " + lab, nn]
    for e in EXP:
        v = d[e]
        row.append([f2(v[0]) + ("*" if v[3] < 0.05 else ""), f"({f2(v[1])}, {f2(v[2])})"])
    body.append(row)
W = [Inches(1.6), Inches(0.7), Inches(0.99), Inches(0.99), Inches(0.99), Inches(0.99)]
make_table([["Outcome", "n", "Mobile phone", "Internet use", "Television", "Radio"]], body, W, group_rows=groups)
table_note("Values are adjusted odds ratios (AOR) or adjusted hazard ratios (AHR) with 95% confidence intervals; * p<0.05. Each model includes all four assets, maternal age, education, wealth quintile, residence, state, religion, union status, employment, health insurance and distance to a facility, plus outcome-specific covariates described in the Methods.")

h2("3.4 Cumulative digital inclusion")
para(f"Each additional asset was associated with higher odds of four or more ANC visits (AOR {ci(idx['anc4'])}), first-trimester ANC (AOR {cis(idx['anc_early'])}), facility delivery (AOR {cis(idx['facility'])}) and skilled attendance (AOR {cis(idx['sba'])}), "
     f"and with lower odds of zero-dose status (AOR {cis(idx['zero_dose'])}). The per-asset association with full basic vaccination was not significant (AOR {cis(idx['full_basic'])}), "
     f"although the categorical index was (joint p={pf(idx['full_basic_pcat'])}). "
     f"Figure 1 shows the adjusted gradients on the absolute scale. Predicted prevalence of four or more ANC visits rose from {R['fig_margins']['anc4'][0][1]:.1f}% at an index of 0 to {R['fig_margins']['anc4'][4][1]:.1f}% at 4, "
     f"facility delivery from {R['fig_margins']['facility'][0][1]:.1f}% to {R['fig_margins']['facility'][4][1]:.1f}%, and zero-dose prevalence fell from {R['fig_margins']['zero_dose'][0][1]:.1f}% to {R['fig_margins']['zero_dose'][4][1]:.1f}%, with most of the fall at the top of the index. "
     f"For survival, the index was associated with higher odds of neonatal death (AOR {cis(M['idx_neonatal'])}) but not with post-neonatal death (AHR {cis(M['idx_postneonatal'])}). "
     f"Unadjusted Kaplan-Meier risk of death by age five fell from {R['km_u5_risk']['0']*1000:.0f} per 1,000 at an index of 0 to {R['km_u5_risk']['3 or 4']*1000:.0f} per 1,000 at 3 or 4, so the crude advantage reversed after adjustment.")
doc.add_picture("../out/figure1.png", width=Inches(6.0))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
doc.paragraphs[-1].paragraph_format.keep_with_next = True
p = doc.add_paragraph()
p.paragraph_format.space_after = Pt(10)
r = p.add_run("Figure 1. ")
r.bold = True
p.add_run("Average adjusted predicted prevalence (95% confidence interval) of maternal care and vaccination outcomes by digital inclusion index score, Nigeria 2024. "
          "Predictions come from survey-weighted logistic models with the index as a categorical term and the covariates listed in Table 3; points are offset horizontally for legibility.")

h2("3.5 Effect modification and sensitivity analyses")
para(f"Associations of the index did not differ significantly by residence for any outcome (Table 4), although the association with full basic vaccination was present in urban areas (AOR {cis(t4['full_basic']['urban'])}) and absent in rural areas (AOR {cis(t4['full_basic']['rural'])}; interaction p={pf(t4['full_basic']['p_int'])}). "
     f"Removing the wealth index from the models strengthened every service association, for example to AOR {cis(t4['facility']['nowealth'])} for facility delivery, and weakened the under-five association (AHR {cis(t4['u5']['nowealth'])}). "
     f"Results with region instead of state fixed effects were similar, except that the index association with full basic vaccination disappeared (AOR {cis(t4['full_basic']['region'])}).")
para(f"Defining internet use as ever use gave results close to the main analysis (facility delivery AOR {cis(S['internet_ever']['facility'])}; zero-dose AOR {cis(S['internet_ever']['zero_dose'])}). "
     f"Among the {n(S['card_only_n'])} children with a card seen, no asset was significantly associated with vaccination, although the internet estimate for zero-dose status kept its direction (AOR {cis(S['card_only']['zero_dose']['internet12'])}). "
     f"Only {pct(S['anc8_prev'])}% of women reached eight or more ANC contacts, and no asset was independently associated with this outcome. "
     f"Restricting survival analysis to births in the past three years left the phone association with under-five death similar (AHR {cis(S['u5_0_35']['mobile'])}). "
     f"Proportional hazards tests gave p>0.05 for all exposures (lowest p={pf(min(R['ph_test'].values()))}, mobile phone), and the largest variance inflation factor among exposures was {max(R['vif'].values()):.2f} (television). "
     f"E-values for the main service associations ranged from {R['evalues']['anc_early|mobile'][0]:.2f} (phone and first-trimester ANC) to {R['evalues']['zero_dose|internet12'][0]:.2f} (internet and zero-dose status); "
     f"for internet use and facility delivery, an unmeasured confounder would need risk ratio associations of {R['evalues']['facility|internet12'][0]:.2f} with both exposure and outcome to explain away the estimate, and {R['evalues']['facility|internet12'][1]:.2f} to move the lower confidence limit to 1.")

caption("Table 4.", "Adjusted association per additional digital or media asset by residence and under alternative model specifications, Nigeria 2024")
lab4 = [("Four or more ANC visits", "anc4"), ("ANC in first trimester", "anc_early"), ("Facility delivery", "facility"),
        ("Skilled birth attendance", "sba"), ("Full basic vaccination", "full_basic"), ("Zero-dose (no DPT1)", "zero_dose"),
        ("Under-five death, AHR", "u5")]
body = []
for lab, k in lab4:
    d = t4[k]
    fm = lambda v: [f2(v[0]), f"({f2(v[1])}, {f2(v[2])})"]
    body.append([lab, fm(d["urban"]), fm(d["rural"]), pf(d["p_int"]), fm(d["nowealth"]), fm(d["region"])])
W = [Inches(1.4), Inches(0.98), Inches(0.98), Inches(0.95), Inches(0.98), Inches(0.98)]
make_table([["Outcome", "Urban", "Rural", "Interaction p", "Without wealth", "Region effects"]], body, W)
table_note("Values are adjusted odds ratios (adjusted hazard ratio for under-five death) with 95% confidence intervals per one-unit increase in the digital inclusion index (0 to 4). Urban and rural estimates come from a model with an index-by-residence product term. 'Without wealth' omits the wealth quintile; 'Region effects' replaces state with region fixed effects.")

# ------------------------------------------------------------------ Discussion
h1("4. Discussion")
para("In this national sample of recent births in Nigeria, a woman's own digital access was consistently associated with greater use of maternal and child health services, independent of household broadcast media and of a broad set of socioeconomic and geographic factors. "
     "Mobile phone ownership tracked ANC attendance and delivery care, and internet use tracked delivery care and protection against zero-dose status. "
     "Television and radio, long the main channels for health campaigns, showed no independent association once personal digital access and wealth were accounted for. "
     "The cumulative index showed graded relationships with service use, but its relationship with child survival was more complex and varied by age at death.")
para("The service findings agree with earlier Nigerian and multi-country work showing better service use among women with mobile phones [@jennings,rotondi] and with studies of media exposure and maternal care [@fatema]. "
     "Our results add that, when personal and household channels are modelled together, the personal channels carry the association. "
     "This fits the view that two-way, individual and on-demand access to information, contacts and transport is more closely tied to care-seeking than one-way broadcast messages, which in Nigeria are also shared across household members who may not control decisions. "
     "Internet use was more strongly associated with facility delivery and skilled attendance than with ANC. Delivery care often depends on arranging transport and reaching a facility at short notice, which digital tools can help with, "
     "whereas ANC may be shaped more by community outreach. The association between internet use and lower zero-dose prevalence is in line with evidence that media exposure raises childhood vaccination in sub-Saharan Africa [@jejaw]. "
     "The weaker results for full basic vaccination, together with their sensitivity to geographic adjustment, suggest that completing the schedule depends more on supply and follow-up than on initial access to information.")
para("The survival findings call for care. The crude data showed the expected pattern, with lower mortality among more connected households, but after adjustment children of mothers with phones or radios had higher recorded neonatal mortality, with no excess after the first month. "
     "We do not think this reflects harm from digital access, for three reasons. "
     "First, DHS birth histories are known to omit some early neonatal deaths [@pullum]. If omission is greater among less educated and less connected women, as seems plausible, recorded neonatal mortality would look higher among more connected women. "
     "Second, facility births include referred and complicated deliveries, and the quality of care in many facilities is poor [@kruk]. The higher recorded neonatal mortality after facility births in our data fits this selection and quality pattern, "
     "although adjusting for place of delivery did not remove the phone association. "
     "Third, the wealth index used for adjustment is built partly from the same household assets [@rutstein], so adjusting for it may over-control for the exposure. Dropping it weakened the under-five association. "
     "The protective direction for television and internet use after the neonatal period is consistent with information pathways acting through care-seeking for childhood illness, where these channels may matter most.")
para("For policy, the results support building maternal and child health programmes on women's own phones and internet access. Reminder messages, booking and transport services, and digital vaccination tracking could build on the associations we observed. "
     f"However, only {pct(inet)}% of women with a recent birth had used the internet and fewer than {round(t1v('Wealth quintile','Poorest','mobile'))}% of the poorest owned a phone, so programmes that rely on these channels risk missing the women at greatest risk. "
     "Closing the gender digital gap [@gsma] and pairing digital tools with outreach for unconnected women would make such programmes more equitable. "
     "Because the survival findings point to the quality of facility-based newborn care, digital tools that bring women to facilities need to be matched by investment in the care they receive there.")
h2("Strengths and limitations")
para("Strengths include the use of the most recent nationally representative survey, design-based variance estimation, separation of personal from household channels with mutual adjustment, coverage of the full continuum of care, state fixed effects, and an extensive set of sensitivity analyses with E-values. "
     "Weighted outcome estimates reproduced the published figures, which supports the coding. "
     "Several limitations apply. The design is cross-sectional and exposures were measured at interview, after many of the births and deaths, so temporal order cannot be assured. "
     "Digital assets may partly mark unmeasured advantage, although the E-values indicate that a confounder would need moderate associations with both exposure and outcome to remove the main findings. "
     "Vaccination by maternal report may be subject to recall bias, and the card-only analysis had limited power. "
     "The survey measured ownership and use but not the content, frequency or purpose of digital use, nor exposure to specific digital health programmes, and household television and radio ownership does not show whether the woman herself listens or watches. "
     "We examined several outcomes and exposures, so a few nominally significant results may be due to chance, although the main findings were consistent across related outcomes and sensitivity analyses. "
     "Finally, the mortality analysis is affected by possible omission of early neonatal deaths.")

# ------------------------------------------------------------------ Conclusion
h1("5. Conclusion")
para("Women's personal digital access, rather than household television or radio, was independently and consistently associated with antenatal care, facility delivery, skilled birth attendance and protection against zero-dose status in Nigeria. "
     "The cumulative digital inclusion index showed graded associations with service use. Digital assets were not associated with lower adjusted child mortality, and the excess in recorded neonatal deaths among more connected women most likely reflects reporting, selective facility use and care quality rather than a harmful effect. "
     "Expanding women's access to phones and the internet, while ensuring that unconnected women are reached and that facility care is of good quality, offers a practical route to better maternal and child health in Nigeria.")

h1("Data availability")
para("The 2024 NDHS data are available on request from the DHS Program (https://dhsprogram.com). The Python scripts and processing log that reproduce every estimate in this paper are provided as supplementary files.", align=WD_ALIGN_PARAGRAPH.LEFT)

# ------------------------------------------------------------------ References
h1("References")
for i, k in enumerate(ORDER, 1):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Inches(0.35)
    p.paragraph_format.first_line_indent = Inches(-0.35)
    p.paragraph_format.space_after = Pt(4)
    p.add_run(f"{i}.\t{REFS[k]}")
unused = [k for k in REFS if k not in ORDER]
assert not unused, unused

# force all runs black Times New Roman
for p in doc.paragraphs:
    for r in p.runs:
        r.font.color.rgb = BLACK
        r.font.name = "Times New Roman"
doc.core_properties.author = ""
doc.core_properties.title = title
doc.save("../out/Manuscript_Digital_Inclusion_MCH_Nigeria.docx")
print("abstract words:", abs_words, "references:", len(ORDER))
