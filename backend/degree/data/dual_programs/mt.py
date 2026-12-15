"""
M&T's Wharton blocks, from a Path what-if for program WU_BS_MAT_U (Jerome Fisher, before a
concentration is declared). Path's public audits are of a plain Wharton student, so the scraped
Wharton tree carries the single-degree blocks. The M&T variant suppresses those and adds these.

Each Path block becomes a group of the same title. Its rules live in the VARIANT block
`<variant>:<Path block code>`, so a block can share with another by naming it, as Business
Breadth does with the M&T block.
"""

from degree.data.dual_programs.helpers import group, leaf, q_any, q_attr, q_course


# The single-degree blocks M&T replaces. U-WFYF (First-Year Foundations) becomes Quantitative/
# Computational Skills; its writing seminar moves to the liberal-arts block.
SUPPRESSED = [
    {"q_contains": "WUCP"},
    {"block_value": "U-WFYF"},
    {"block_value": "U-WBUS"},
    {"block_value": "U-WLAS"},
    {"block_value": "U-WBBR2"},
]

SENIOR_DESIGN = [
    "BE-4950",
    "BE-4980",
    "CBE-4000",
    "CBE-4590",
    "CIS-4000",
    "CIS-4970",
    "CIS-4980",
    "ESE-4500",
    "EAS-4990",
    "MEAM-4450",
    "MSE-4950",
]

# The plain-Wharton rules Path reuses for M&T. Introductory Economics is not given its own
# course code on the what-if; the audit names BEPP 1000.
INTRODUCTORY_ECONOMICS = (
    "<Q: (OR: ('full_code', 'BEPP-1000'), ('full_code', 'ECON-0110'), "
    "(AND: ('department__code', 'ECON'), ('semester__lt', '2022B')))>"
)
CRITICAL_WRITING = (
    "<Q: (AND: ('code__gte', '0000'), ('code__lte', '0991'), ('department__code', 'WRIT'), "
    "(NOT (OR: ('full_code__startswith', 'WRIT-135'), ('full_code__startswith', 'WRIT-138'))))>"
)
GLOBAL_ECONOMY = (
    "<Q: (OR: ('attributes__code__in', ['WUGE']), ('full_code', 'FNCE-2190'), "
    "('full_code', 'HCMG-2040'))>"
)

# AP and placement credit (FREN 1000 and the same number in the other languages) carries WUHM,
# not WUFL, so the attribute-only language rule files it under humanities and will not take a drop.
AP_LANGUAGE = [
    "ARAB-1000",
    "CHIN-1000",
    "FREN-1000",
    "GRMN-1000",
    "GREK-1000",
    "HEBR-1000",
    "HIND-1000",
    "ITAL-1000",
    "JPAN-1000",
    "KORN-1000",
    "LATN-1000",
    "PRTG-1000",
    "RUSS-1000",
    "SPAN-1000",
]
_AP_LANGUAGE_Q = ", ".join(f"('full_code', '{code}')" for code in AP_LANGUAGE)
FOREIGN_LANGUAGE = f"<Q: (OR: ('attributes__code__in', ['WUFL']), {_AP_LANGUAGE_Q})>"
HUMANITIES = (
    "<Q: (AND: ('attributes__code__in', ['WUHM', 'WUSS']), " f"(NOT (OR: {_AP_LANGUAGE_Q})))>"
)

MINOR = {"kind": "MINOR", "value": None}

# Wharton major code -> the department its 4 CU concentration is taught in.
# Path leaves this block empty until the student declares one (major WUNG on WU_BS_MAT_U).
CONCENTRATION_DEPARTMENTS = {
    "ACCT": "ACCT",
    "BEPP": "BEPP",
    "BEPT": "BEPP",
    "BHEC": "BEPP",
    "FNCE": "FNCE",
    "FNCS": "FNCE",
    "HCMG": "HCMG",
    "HCMP": "HCMG",
    "LGST": "LGST",
    "MGMT": "MGMT",
    "MKTG": "MKTG",
    "OIDD": "OIDD",
    "REAL": "REAL",
    "SDSD": "STAT",
    "STAT": "STAT",
}

# Breadth is 3 CU of upper-level courses in these departments, never the concentration's own.
BREADTH_DEPARTMENTS = [
    "ACCT",
    "BEPP",
    "FNCE",
    "HCMG",
    "LGST",
    "MGMT",
    "MKTG",
    "OIDD",
    "REAL",
    "STAT",
    "WH",
]


def concentration_department(major: str | None) -> str | None:
    return CONCENTRATION_DEPARTMENTS.get((major or "").strip().upper())


def _upper_level(department: str) -> str:
    return f"<Q: (AND: ('department__code', '{department}'), ('code__gte', '2000'))>"


def _breadth_outside(department: str) -> str:
    others = ", ".join(
        f"('department__code', '{code}')" for code in BREADTH_DEPARTMENTS if code != department
    )
    return f"<Q: (AND: (OR: {others}), ('code__gte', '2000'))>"


def _blocks(code: str) -> list[dict]:
    quantitative = f"{code}:U-WQCS"
    business = f"{code}:U-WBUS"
    liberal_arts = f"{code}:U-WLAS"
    breadth = f"{code}:U-WBBR2"
    concentration = f"{code}:CONC"
    program = f"{code}:U-MT"

    def business_leaf(title, q, **kwargs):
        return leaf(title, q, business, share_targets=[MINOR], **kwargs)

    def liberal_arts_leaf(title, q, **kwargs):
        return leaf(title, q, liberal_arts, share_targets=[MINOR], **kwargs)

    # A student exempt from the language requirement has it waived, not a different tree.
    communication = [
        liberal_arts_leaf("Critical Writing Seminar", CRITICAL_WRITING, credits=1),
        liberal_arts_leaf("Foreign Language Proficiency", FOREIGN_LANGUAGE, credits=1),
    ]

    return [
        group(
            "Quantitative/Computational Skills",
            quantitative,
            [
                leaf("Calculus I", q_course("MATH-1400"), quantitative, num=1),
                # The what-if hides the second choice once the rule is complete. Both stay.
                leaf("Calculus II", q_any(["MATH-1410", "MATH-1610"]), quantitative, num=1),
                leaf(
                    "Engineering Probability",
                    q_any(["ESE-3010", "STAT-4300"]),
                    quantitative,
                    num=1,
                ),
                leaf(
                    "Statistical Inference", q_any(["STAT-4310", "ESE-4020"]), quantitative, num=1
                ),
            ],
        ),
        group(
            "Business Fundamentals",
            business,
            [
                group(
                    "Leadership Journey",
                    business,
                    [
                        business_leaf("Business and You", q_course("WH-1010"), credits=0.5),
                        business_leaf(
                            "Business Communication", q_any(["WH-2010", "WH-2011"]), credits=0.5
                        ),
                        # The what-if hides WH 3010 (HideFromAdvice) and keeps MGMT 3010.
                        business_leaf(
                            "Teamwork and Interpersonal Influence",
                            q_course("MGMT-3010"),
                            credits=0.5,
                        ),
                        business_leaf(
                            "Engineering Senior Design Course", q_any(SENIOR_DESIGN), credits=1
                        ),
                    ],
                ),
                group(
                    "Fundamentals",
                    business,
                    [
                        business_leaf("Introductory Economics", INTRODUCTORY_ECONOMICS, credits=1),
                        business_leaf(
                            "Accounting and Financial Reporting", q_course("ACCT-1010"), num=1
                        ),
                        business_leaf("Strategic Cost Analysis", q_course("ACCT-1020"), num=1),
                        business_leaf(
                            "Managerial Economics",
                            q_any(["BEPP-2500", "BEPP-2508", "ECON-2100"]),
                            num=1,
                        ),
                        business_leaf(
                            "Corporate Finance", q_any(["FNCE-1000", "FNCE-1008"]), num=1
                        ),
                        business_leaf(
                            "Monetary and Global Economics",
                            q_any(["FNCE-1010", "FNCE-1018"]),
                            credits=1,
                        ),
                        business_leaf("Introduction to Management", q_course("MGMT-1010"), num=1),
                        business_leaf(
                            "Introduction to Marketing", q_any(["MKTG-1010", "MKTG-1018"]), num=1
                        ),
                        business_leaf(
                            "Social Values",
                            q_any(
                                [
                                    "CIS-4230",
                                    "EAS-2030",
                                    "LGST-1000",
                                    "LGST-1008",
                                    "LGST-1010",
                                    "LGST-1018",
                                ]
                            ),
                            num=1,
                        ),
                    ],
                ),
                business_leaf("Global Economy, Business and Society", GLOBAL_ECONOMY, credits=1),
            ],
        ),
        group(
            "Liberal Arts and Sciences",
            liberal_arts,
            [
                liberal_arts_leaf("Humanities/Social Science Requirements", HUMANITIES, credits=2),
                # 2 CU of WUCN or WUCU, and at least one of them Non-US. Path shows this as one
                # list plus that minimum.
                liberal_arts_leaf(
                    "Student must take at least one Non-U.S. Cross-Cultural Course",
                    q_attr("WUCN"),
                    credits=1,
                ),
                liberal_arts_leaf("Cross-Cultural Requirement", q_attr("WUCN", "WUCU"), credits=1),
                group("Communication Requirements", liberal_arts, communication),
            ],
        ),
        # Until a concentration is declared, Path withholds both lists. composition keeps only
        # the leaf for the Wharton degree's department, or these two placeholders.
        group(
            "Business Breadth",
            breadth,
            [
                leaf(
                    "Business Breadth requirements are under development",
                    "<Q: (AND: ('full_code', 'MANT-BREADTH'))>",
                    breadth,
                    credits=3,
                ),
                *[
                    leaf(
                        f"Business Breadth outside {department}",
                        _breadth_outside(department),
                        breadth,
                        credits=3,
                        share_targets=[MINOR],
                    )
                    for department in sorted(set(CONCENTRATION_DEPARTMENTS.values()))
                ],
            ],
        ),
        group(
            "Concentration",
            concentration,
            [
                leaf(
                    "Concentration Undeclared",
                    "<Q: (AND: ('full_code', 'MANT-CONC'))>",
                    concentration,
                    credits=4,
                ),
                *[
                    leaf(
                        f"Concentration ({department})",
                        _upper_level(department),
                        concentration,
                        credits=4,
                    )
                    for department in sorted(set(CONCENTRATION_DEPARTMENTS.values()))
                ],
            ],
        ),
        group(
            "Jerome Fisher Program in Management and Technology",
            program,
            [
                leaf(
                    "M&T Program First Year Seminar",
                    q_any(["OIDD-2340", "OIDD-3990"]),
                    program,
                    num=1,
                    credits=0.5,
                ),
                leaf("Management of Technology", q_course("MGMT-2370"), program, num=1),
            ],
        ),
    ]


# code -> (name, rules, suppressed matchers)
VARIANTS = {
    "WH_MT": ("M&T", lambda: _blocks("WH_MT"), SUPPRESSED),
}

ATTRIBUTE_CODES = {"WUHM", "WUSS", "WUCN", "WUCU", "WUFL", "WUCP", "WUGE"}

FULL_CODES = {
    "OIDD-2340",
    "MGMT-2370",
    "BEPP-1000",
    "MATH-1400",
    "MATH-1410",
    "ESE-3010",
    "STAT-4300",
    "ESE-4020",
    "STAT-4310",
    "EAS-2030",
    "CIS-4230",
}
