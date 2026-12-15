import { DegreeListing, DualProgram } from "@/types";
import { concentrationKey, defaultYear } from "@/utils/degreeChoice";
import { SchoolSelection } from "@/utils/parseUtils";
import { programSides } from "@/components/OnboardingPanels/DualProgramField";
import { schoolOptions } from "@/components/OnboardingPanels/SharedComponents";

const SCHOOL_BY_PROGRAM: { [program: string]: string } = {
  AU_BA: "BA",
  EU_BSE: "BSE",
  EU_BAS: "BAS",
  WU_BS: "BS",
};

export type ProgramSide = "left" | "right";

export type OpenSide = {
  side: ProgramSide;
  schools: { value: string; label: string }[];
  majors: string[];
};

const schoolForProgram = (code: string) =>
  schoolOptions.find((option) => option.value === SCHOOL_BY_PROGRAM[code]);

export const schoolsForSide = (program: DualProgram, side: ProgramSide) => {
  const seen = new Set<string>();
  return program[`${side}_programs`].flatMap((code) => {
    const school = schoolForProgram(code);
    if (!school || seen.has(school.value)) return [];
    seen.add(school.value);
    return [school];
  });
};

// Sides the chosen program still needs a degree for.
export const openSides = (
  program: DualProgram | undefined,
  selections: SchoolSelection[]
): OpenSide[] => {
  if (!program) return [];
  return (["left", "right"] as ProgramSide[]).flatMap((side) => {
    if (programSides(program, selections)[side]) return [];
    return [
      {
        side,
        schools: schoolsForSide(program, side),
        majors: program[`${side}_allowed_majors`],
      },
    ];
  });
};

const definitePrimary = (
  school: { value: string },
  majors: string[],
  degrees: DegreeListing[] | undefined,
  startYear: number | null
) => {
  if (!degrees || majors.length !== 1) return null;
  const rows = degrees.filter(
    (degree) => degree.degree === school.value && degree.major === majors[0]
  );
  if (!rows.length) return null;
  const concentrations = new Set(rows.map((row) => concentrationKey(row)));
  if (concentrations.size > 1) return null;
  const year = defaultYear(
    rows.map((row) => row.year),
    startYear
  );
  const row = rows.find((item) => item.year === year) ?? rows[0];
  return {
    value: row,
    label: `${row.major_name || row.major} (${row.year})`,
  };
};

// Add a school card for each side that names one school, and fill a major when only one
// qualifies. Cards and additional majors already on the plan stay.
export const addRequiredDegrees = (
  program: DualProgram,
  selections: SchoolSelection[],
  degrees: DegreeListing[] | undefined,
  startYear: number | null
): SchoolSelection[] => {
  let next = selections;
  (["left", "right"] as ProgramSide[]).forEach((side) => {
    if (programSides(program, next)[side]) return;
    const schools = schoolsForSide(program, side);
    if (schools.length !== 1) return;
    const school = schools[0];
    const allowed = program[`${side}_allowed_majors`];
    const definite = definitePrimary(school, allowed, degrees, startYear);
    const catalogHasMajor =
      allowed.length === 1 &&
      degrees?.some((degree) => degree.degree === school.value && degree.major === allowed[0]);
    const preset = !definite && catalogHasMajor ? allowed[0] : undefined;
    const existing = next.filter((selection) => selection.school.value === school.value);
    const card = {
      key: `required-${program.code}-${side}`,
      school,
      primary: definite,
      additional: [],
      minors: [],
      presetMajor: preset,
    };

    if (!existing.length) {
      if (!next.some((selection) => selection.key === card.key)) next = [...next, card];
      return;
    }
    if (definite) {
      const empty = existing.find((selection) => !selection.primary);
      if (empty) {
        next = next.map((selection) =>
          selection === empty
            ? { ...selection, primary: definite, presetMajor: undefined }
            : selection
        );
      } else if (!existing.some((selection) => selection.primary?.value.major === allowed[0])) {
        if (!next.some((selection) => selection.key === card.key)) next = [...next, card];
      }
      return;
    }
    if (preset) {
      const empty = existing.find((selection) => !selection.primary);
      const alreadyNamed = existing.some(
        (selection) =>
          selection.presetMajor === preset || selection.primary?.value.major === preset
      );
      if (empty && empty.presetMajor !== preset) {
        next = next.map((selection) =>
          selection === empty ? { ...selection, presetMajor: preset } : selection
        );
      } else if (!empty && !alreadyNamed && !next.some((selection) => selection.key === card.key)) {
        next = [...next, card];
      }
    }
  });
  return next;
};

// The coordinated programs whose two sides the current primary majors already fill.
// A pair matches at most one: the allowed majors do not overlap on the same two schools.
export const matchingPrograms = (
  programs: DualProgram[],
  selections: SchoolSelection[]
): DualProgram[] =>
  programs.filter((program) => {
    const sides = programSides(program, selections);
    return Boolean(sides.left && sides.right);
  });

// Non-College duals plan five academic years. Every coordinated program is one, and so is
// an uncoordinated pair of schools once the student has chosen the program. College-only
// plans stay at four.
export const degreeSpan = (dual: boolean) => (dual ? 5 : 4);
