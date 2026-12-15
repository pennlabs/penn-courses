from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.test import TestCase
from rest_framework.test import APIClient

from degree.data.dual_programs import load
from degree.models import Degree, DegreePlan, DualProgram, PDPBetaUser, Rule
from degree.utils.degree_logic import allocate_rules, map_rules_and_degrees

from .test_composition import course


def worth(full_code, credits="1", attributes=()):
    row = course(full_code, attributes)
    row.credits = Decimal(credits)
    row.save(update_fields=["credits"])
    return row


class DualDegreeCurriculumTest(TestCase):
    def setUp(self):
        load()
        self.person = get_user_model().objects.create_user(username="dual", password="x")
        PDPBetaUser.objects.create(person=self.person)

    def plan_with(self, name, dual_code, left, right):
        plan = DegreePlan.objects.create(
            name=name,
            person=self.person,
            dual_program=DualProgram.objects.get(code=dual_code),
        )
        plan.degrees.add(left, right)
        return plan

    def rules(self, plan):
        return map_rules_and_degrees(plan).rule_to_component

    def rule(self, plan, title):
        return next(rule for rule in self.rules(plan) if rule.title == title)

    def huntsman(self, name, concentration="", concentration_name=None):
        inst = Degree.objects.create(
            program="AU_BA",
            degree="BA",
            major="INST",
            concentration=concentration,
            concentration_name=concentration_name,
            year=2026,
        )
        wharton = Degree.objects.create(program="WU_BS", degree="BS", major="WH", year=2026)
        return self.plan_with(name, "HUNTSMAN", inst, wharton)

    def test_spanish_concentration_takes_four_cu_of_that_language_only(self):
        plan = self.huntsman("es", "SPAN", "Spanish")
        language = self.rule(plan, "SPAN language")
        for code in ("SPAN-1100", "SPAN-1200", "SPAN-1300", "SPAN-1400", "FREN-1100", "FREN-1200"):
            worth(code)
        self.assertTrue(language.evaluate(["SPAN-1100", "SPAN-1200", "SPAN-1300", "SPAN-1400"]))
        self.assertFalse(language.evaluate(["SPAN-1100", "SPAN-1200", "FREN-1100", "FREN-1200"]))
        self.assertNotIn("FREN language", {rule.title for rule in self.rules(plan)})

    def test_no_concentration_still_needs_four_cu_in_one_language(self):
        plan = self.huntsman("any")
        group = self.rule(plan, "SPAN language").parent
        for code in (
            "SPAN-1100",
            "SPAN-1200",
            "SPAN-1300",
            "SPAN-1400",
            "FREN-1100",
            "FREN-1200",
            "FREN-1300",
            "FREN-1400",
        ):
            worth(code)
        self.assertFalse(group.evaluate(["SPAN-1100", "SPAN-1200", "FREN-1100", "FREN-1200"]))
        self.assertTrue(group.evaluate(["SPAN-1100", "SPAN-1200", "SPAN-1300", "SPAN-1400"]))
        self.assertTrue(group.evaluate(["FREN-1100", "FREN-1200", "FREN-1300", "FREN-1400"]))

    def test_language_courses_stay_inside_0500_to_4999(self):
        plan = self.huntsman("bounds", "SPAN", "Spanish")
        language = self.rule(plan, "SPAN language")
        worth("SPAN-0400", "4")
        worth("SPAN-0500", "4")
        worth("SPAN-4999", "4")
        worth("SPAN-5000", "4")
        self.assertFalse(language.evaluate(["SPAN-0400"]))
        self.assertFalse(language.evaluate(["SPAN-5000"]))
        self.assertTrue(language.evaluate(["SPAN-0500"]))
        self.assertTrue(language.evaluate(["SPAN-4999"]))

    def test_capstone_is_a_thesis_or_both_courses_of_the_pair(self):
        plan = self.huntsman("cap")
        capstone = self.rule(plan, "INSP 4998").parent
        for code in ("INSP-4998", "INSP-4999", "MGMT-4090", "INSP-4997"):
            worth(code)
        self.assertTrue(capstone.evaluate(["INSP-4998"]))
        self.assertTrue(capstone.evaluate(["INSP-4999"]))
        self.assertFalse(capstone.evaluate(["MGMT-4090"]))
        self.assertFalse(capstone.evaluate(["INSP-4997"]))
        self.assertTrue(capstone.evaluate(["MGMT-4090", "INSP-4997"]))

    def test_area_studies_counts_any_course_toward_its_three_cu(self):
        # The published major asks for the target-language region, chosen with an advisor.
        # No attribute marks that region, so the audit accepts any course.
        plan = self.huntsman("area")
        area = self.rule(plan, "Area Studies")
        for code in ("CIS-1100", "CIS-1200", "CIS-1600"):
            worth(code)
        self.assertFalse(area.evaluate(["CIS-1100"]))
        self.assertTrue(area.evaluate(["CIS-1100", "CIS-1200", "CIS-1600"]))

    def test_a_semester_abroad_is_not_a_requirement_the_audit_can_see(self):
        plan = self.huntsman("abroad")
        titles = {rule.title.lower() for rule in self.rules(plan)}
        self.assertFalse(any("abroad" in title for title in titles))

    def test_huntsman_can_waive_a_rule_that_is_not_the_wharton_language(self):
        plan = self.huntsman("waive-other")
        writing = Rule.objects.create(
            title="Critical Writing",
            q=repr(Q(full_code="WRIT-0020")),
            num=1,
            block_type="OTHER",
            block_value="U-WLAS",
        )
        plan.degrees.get(program="WU_BS").rules.add(writing)
        client = APIClient()
        client.force_login(self.person)
        response = client.post(
            f"/api/degree/degreeplans/{plan.id}/waivers",
            {"rule_ids": [writing.id]},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(plan.waived_rules.filter(id=writing.id).exists())

    def test_international_studies_rules_appear_only_on_a_huntsman_plan(self):
        inst = Degree.objects.create(program="AU_BA", degree="BA", major="INST", year=2026)
        plan = DegreePlan.objects.create(name="plain", person=self.person)
        plan.degrees.add(inst)
        titles = {rule.title for rule in self.rules(plan)}
        self.assertNotIn("SPAN language", titles)
        self.assertNotIn("Huntsman First-Year Seminar", titles)
        self.assertEqual(DualProgram.objects.get(code="HUNTSMAN").left_allowed_majors, ["INST"])

    def test_two_us_courses_do_not_finish_the_non_us_cross_cultural_rule(self):
        cis = Degree.objects.create(program="EU_BSE", degree="BSE", major="CIS", year=2026)
        wharton = Degree.objects.create(program="WU_BS", degree="BS", major="WH", year=2026)
        plan = self.plan_with("mt-us", "MT", cis, wharton)
        non_us = self.rule(plan, "Student must take at least one Non-U.S. Cross-Cultural Course")
        either = self.rule(plan, "Cross-Cultural Requirement")
        worth("HIST-1000", attributes=("WUCU",))
        worth("HIST-1100", attributes=("WUCU",))
        worth("HIST-2000", attributes=("WUCN",))
        worth("HIST-2100", attributes=("WUCN",))
        self.assertFalse(non_us.evaluate(["HIST-1000", "HIST-1100"]))
        self.assertTrue(either.evaluate(["HIST-1000"]))
        self.assertTrue(non_us.evaluate(["HIST-2000"]))
        self.assertTrue(either.evaluate(["HIST-2100"]))
        plan_rules = map_rules_and_degrees(plan)
        selected, _, _ = allocate_rules(
            "HIST-2000",
            plan_rules.rules_per_component,
            plan_rules.rule_to_component,
            plan_rules.double_counts,
            satisfied_rules=set(),
        )
        self.assertNotIn(
            "Business Breadth requirements are under development",
            {rule.title for rule in selected},
        )

    def test_ap_language_fills_the_language_rule_and_not_humanities(self):
        cis = Degree.objects.create(program="EU_BSE", degree="BSE", major="CIS", year=2026)
        wharton = Degree.objects.create(program="WU_BS", degree="BS", major="WH", year=2026)
        plan = self.plan_with("mt-hum", "MT", cis, wharton)
        language = self.rule(plan, "Foreign Language Proficiency")
        humanities = self.rule(plan, "Humanities/Social Science Requirements")
        worth("FREN-1000", attributes=("WUHM", "WUFL"))
        worth("HIST-0100", attributes=("WUHM",))
        worth("HIST-0200", attributes=("WUSS",))
        self.assertTrue(language.evaluate(["FREN-1000"]))
        self.assertFalse(humanities.evaluate(["FREN-1000"]))
        self.assertTrue(humanities.evaluate(["HIST-0100", "HIST-0200"]))

    def test_engineering_ethics_fills_m_and_t_social_values(self):
        cis = Degree.objects.create(program="EU_BSE", degree="BSE", major="CIS", year=2026)
        wharton = Degree.objects.create(program="WU_BS", degree="BS", major="WH", year=2026)
        plan = self.plan_with("mt-ethics", "MT", cis, wharton)
        social = self.rule(plan, "Social Values")
        worth("EAS-2030")
        worth("CIS-4230")
        self.assertTrue(social.evaluate(["EAS-2030"]))
        self.assertTrue(social.evaluate(["CIS-4230"]))

    def test_either_calculus_ii_fills_the_m_and_t_quantitative_rule(self):
        cis = Degree.objects.create(program="EU_BSE", degree="BSE", major="CIS", year=2026)
        wharton = Degree.objects.create(program="WU_BS", degree="BS", major="WH", year=2026)
        plan = self.plan_with("mt-calc", "MT", cis, wharton)
        calculus = self.rule(plan, "Calculus II")
        worth("MATH-1410")
        worth("MATH-1610")
        self.assertTrue(calculus.evaluate(["MATH-1410"]))
        self.assertTrue(calculus.evaluate(["MATH-1610"]))

    def test_oidd_3990_fills_the_first_year_seminar_and_later_courses_are_not_required(self):
        cis = Degree.objects.create(program="EU_BSE", degree="BSE", major="CIS", year=2026)
        wharton = Degree.objects.create(program="WU_BS", degree="BS", major="WH", year=2026)
        plan = self.plan_with("mt-sem", "MT", cis, wharton)
        seminar = self.rule(plan, "M&T Program First Year Seminar")
        worth("OIDD-3990")
        self.assertTrue(seminar.evaluate(["OIDD-3990"]))
        titles = {rule.title for rule in self.rules(plan)}
        self.assertNotIn("OIDD 2360", titles)
        self.assertFalse(any("2380" in title for title in titles))

    def test_engineering_senior_design_fills_the_leadership_capstone(self):
        cis = Degree.objects.create(program="EU_BSE", degree="BSE", major="CIS", year=2026)
        wharton = Degree.objects.create(program="WU_BS", degree="BS", major="WH", year=2026)
        plan = self.plan_with("mt-design", "MT", cis, wharton)
        design = self.rule(plan, "Engineering Senior Design Course")
        worth("BE-4950")
        worth("MGMT-4090", attributes=("WUCP",))
        self.assertTrue(design.evaluate(["BE-4950"]))
        self.assertFalse(design.evaluate(["MGMT-4090"]))
        self.assertEqual(DualProgram.objects.get(code="MT").cu_floor, Decimal("46"))

    def test_lsm_proseminar_fills_breadth_and_sector_7_but_not_sector_1(self):
        biol = Degree.objects.create(program="AU_BA", degree="BA", major="BIOL", year=2026)
        wharton = Degree.objects.create(program="WU_BS", degree="BS", major="WH", year=2026)
        society = Rule.objects.create(
            title="Sector 1: Society",
            q=repr(Q(attributes__code__in=["AUSO"])),
            num=1,
            block_type="OTHER",
            block_value="U-GE-SCTR",
        )
        biol.rules.add(society)
        plan = self.plan_with("lsm-pro", "LSM", biol, wharton)
        titles = {rule.title for rule in self.rules(plan)}
        self.assertNotIn("Sector 1: Society", titles)
        sector = self.rule(plan, "Sector 7: Natural Science Across Disciplines")
        breadth = self.rule(plan, "Business Breadth")
        worth("LSMP-1210")
        worth("FNCE-1000")
        worth("ACCT-1010")
        worth("FNCE-1010")
        self.assertTrue(sector.evaluate(["LSMP-1210"]))
        self.assertFalse(breadth.evaluate(["FNCE-1000", "FNCE-1010"]))
        self.assertTrue(breadth.evaluate(["LSMP-1210", "FNCE-1000", "ACCT-1010"]))

    def test_lsm_capstone_is_two_cu_and_covers_technology(self):
        biol = Degree.objects.create(program="AU_BA", degree="BA", major="BIOL", year=2026)
        wharton = Degree.objects.create(program="WU_BS", degree="BS", major="WH", year=2026)
        teamwork = Rule.objects.create(
            title="Teamwork and Interpersonal Influence",
            q=repr(Q(full_code="MGMT-3010")),
            num=1,
            block_type="OTHER",
            block_value="U-WBUS",
        )
        wharton.rules.add(teamwork)
        plan = self.plan_with("lsm-cap", "LSM", biol, wharton)
        capstone = self.rule(plan, "LSM Capstone")
        technology = self.rule(plan, "Technology, Innovation, and Analytics")
        worth("LSMP-4210")
        worth("LSMP-4210A")
        self.assertNotIn(
            "Teamwork and Interpersonal Influence",
            {rule.title for rule in self.rules(plan)},
        )
        self.assertFalse(capstone.evaluate(["LSMP-4210"]))
        self.assertTrue(capstone.evaluate(["LSMP-4210", "LSMP-4210A"]))
        self.assertTrue(technology.evaluate(["LSMP-4210"]))
        self.assertEqual(DualProgram.objects.get(code="LSM").cu_floor, Decimal("43"))

    def test_viper_keeps_the_two_majors_and_adds_no_program_courses(self):
        program = DualProgram.objects.get(code="VIPER")
        self.assertEqual(set(program.left_allowed_majors), {"CHEM", "PHYS", "EESC", "MATH"})
        self.assertIn("EU_BSE", program.right_programs)
        self.assertIsNone(program.cu_floor)
        phys = Degree.objects.create(program="AU_BA", degree="BA", major="PHYS", year=2026)
        meam = Degree.objects.create(program="EU_BSE", degree="BSE", major="MEAM", year=2026)
        plan = self.plan_with("viper", "VIPER", phys, meam)
        titles = {rule.title for rule in self.rules(plan)}
        self.assertFalse(any(title.startswith("VIPR") for title in titles))
        self.assertNotIn("Thermodynamics", titles)

    def test_m_and_t_concentration_is_four_cu_and_breadth_excludes_it(self):
        cis = Degree.objects.create(program="EU_BSE", degree="BSE", major="CIS", year=2026)
        finance = Degree.objects.create(program="WU_BS", degree="BS", major="FNCS", year=2026)
        plan = self.plan_with("mt-fnce", "MT", cis, finance)
        concentration = self.rule(plan, "Concentration (FNCE)")
        breadth = self.rule(plan, "Business Breadth outside FNCE")
        titles = {rule.title for rule in self.rules(plan)}
        self.assertNotIn("Concentration Undeclared", titles)
        self.assertNotIn("Business Breadth requirements are under development", titles)
        worth("FNCE-2500", credits="4")
        worth("FNCE-1000")
        worth("ACCT-2020")
        worth("MKTG-2120")
        worth("OIDD-2200")
        self.assertTrue(concentration.evaluate(["FNCE-2500"]))
        self.assertFalse(concentration.evaluate(["FNCE-1000"]))
        self.assertFalse(breadth.evaluate(["FNCE-2500"]))
        self.assertFalse(breadth.evaluate(["ACCT-2020", "MKTG-2120"]))
        self.assertTrue(breadth.evaluate(["ACCT-2020", "MKTG-2120", "OIDD-2200"]))

    def test_undeclared_m_and_t_concentration_accepts_no_courses(self):
        cis = Degree.objects.create(program="EU_BSE", degree="BSE", major="CIS", year=2026)
        undeclared = Degree.objects.create(program="WU_BS", degree="BS", major="WUNG", year=2026)
        plan = self.plan_with("mt-open", "MT", cis, undeclared)
        titles = {rule.title for rule in self.rules(plan)}
        self.assertIn("Concentration Undeclared", titles)
        self.assertIn("Business Breadth requirements are under development", titles)
        self.assertFalse(any(title.startswith("Concentration (") for title in titles))
        worth("FNCE-2500", credits="4")
        self.assertFalse(self.rule(plan, "Concentration Undeclared").evaluate(["FNCE-2500"]))
        self.assertFalse(
            self.rule(plan, "Business Breadth requirements are under development").evaluate(
                ["ACCT-2020", "MKTG-2120", "OIDD-2200"]
            )
        )
