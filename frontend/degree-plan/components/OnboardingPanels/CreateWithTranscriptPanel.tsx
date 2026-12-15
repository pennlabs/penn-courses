import { ArrowLeftIcon } from "@radix-ui/react-icons";
import {
  Dispatch,
  SetStateAction,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { BackButton, NextButton } from "./SharedComponents";
import { PulseLoader } from "react-spinners";
import {
  DegreeListing,
  DegreePlan,
  DualProgram,
  Major,
  Minor,
  Options,
} from "@/types";
import useSWR from "swr";
import {
  getLocalSemestersKey,
  interpolateSemesters,
} from "@/components/FourYearPlan/Semesters";
import { TRANSFER_CREDIT_SEMESTER_KEY } from "@/constants";
import { postFetcher, getCsrf } from "@/hooks/swrcrud";
import { CourseLevel, SchoolSelection } from "@/utils/parseUtils";
import { Field, FieldLabel, Required } from "./onboardingStyles";
import {
  Body,
  Card,
  FieldError,
  Footer,
  Header,
  Page,
  ScrollArea,
  ScrollContent,
  Section,
  TextInput,
  Title,
} from "./formLayout";
import SchoolsField from "./SchoolsField";
import ImportedCourses from "./ImportedCourses";
import { placePrograms, setDualProgram } from "./placePrograms";
import DualProgramField, {
  programError,
  programSides,
} from "./DualProgramField";
import YearFields, { YearOption, yearOption, yearsInOrder } from "./YearFields";
import { useDualProgramChoice } from "@/hooks/useDualProgramChoice";
import { addRequiredDegrees, degreeSpan } from "@/utils/coordinatedProgram";

type WelcomeLayoutProps = {
  inputtedStartingYear: YearOption | null;
  inputtedGraduationYear: YearOption | null;
  scrapedCourses: any;
  // Which transcript record each scraped course is on; empty unless the transcript has a
  // masters record.
  courseLevels?: { [course: string]: CourseLevel };
  setCurrentPage: Dispatch<SetStateAction<number>>;
  setActiveDegreeplan: (arg0: DegreePlan) => void;
  inputtedSelections: SchoolSelection[];
  // Code of the coordinated program the transcript names, e.g. "MT".
  inputtedDualProgram?: string | null;
  setShowOnboardingModal: (arg0: boolean) => void;
  canExit?: boolean;
  onExit?: () => void;
};

export default function CreateWithTranscriptPanel({
  inputtedStartingYear,
  inputtedGraduationYear,
  scrapedCourses,
  courseLevels = {},
  setCurrentPage,
  setActiveDegreeplan,
  inputtedSelections,
  inputtedDualProgram = null,
  setShowOnboardingModal,
  canExit = false,
  onExit,
}: WelcomeLayoutProps) {
  const [startingYear, setStartingYear] = useState<YearOption | null>(
    inputtedStartingYear
  );
  const [graduationYear, setGraduationYear] = useState<YearOption | null>(
    inputtedGraduationYear
  );

  const [selections, setSelections] = useState<SchoolSelection[]>(
    inputtedSelections
  );
  const [degreeID, setDegreeID] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [name, setName] = useState("");

  const [nameAlreadyExists, setNameAlreadyExists] = useState(false);
  const [createFailed, setCreateFailed] = useState(false);

  const { data: options } = useSWR<Options>("/api/options");
  const { data: degrees, isLoading: isLoadingDegrees } = useSWR<
    DegreeListing[]
  >(`/api/degree/degrees`);
  const { data: standaloneMajors, isLoading: isLoadingMajors } = useSWR<
    Major[]
  >(`/api/degree/majors`);
  const { data: minors, isLoading: isLoadingMinors } = useSWR<Minor[]>(
    `/api/degree/minors`
  );
  const { data: dualPrograms, isLoading: isLoadingDualPrograms } = useSWR<
    DualProgram[]
  >(`/api/degree/dual-programs`);
  const { code: dualProgramCode, onChange: onDualProgram } = useDualProgramChoice(
    inputtedDualProgram
  );
  const dualProgram = dualPrograms?.find(
    (program) => program.code === dualProgramCode
  );
  useEffect(() => {
    if (!dualProgram) return;
    setSelections((current) =>
      addRequiredDegrees(dualProgram, current, degrees, startingYear?.value ?? null)
    );
  }, [dualProgram, degrees, startingYear]);
  const graduationTouched = useRef(false);
  useEffect(() => {
    if (!startingYear || graduationTouched.current) return;
    const next = startingYear.value + degreeSpan(Boolean(dualProgramCode));
    setGraduationYear((current) =>
      current?.value === next ? current : { value: next, label: next }
    );
  }, [startingYear, dualProgramCode]);

  // Workaround solution to only input courses once degree has been created and degreeID exists.
  // Will likely change in the future!
  useEffect(() => {
    if (degreeID) {
      const toFullCode = (course: string) =>
        course.replace(" ", "-").toUpperCase();
      const levels = Object.fromEntries(
        Object.entries(courseLevels).map(([course, level]) => [
          toFullCode(course),
          level,
        ])
      );
      const courses = scrapedCourses.map((semester: any) => {
        const rawSem = semester.sem;
        let sem: string;
        if (rawSem === "_TRAN") {
          sem = "_TRAN";
        } else {
          const year = rawSem.match(/(\d+)/)[0];
          const suffix = rawSem.includes("spring")
            ? "A"
            : rawSem.includes("summer")
            ? "B"
            : "C";
          sem = year + suffix;
        }
        return {
          sem,
          courses: semester.courses.map(toFullCode),
        };
      });

      if (courses.length === 0) {
        setShowOnboardingModal(false);
      } else {
        postFetcher(`/api/degree/onboard-from-transcript/${degreeID}`, {
          courses,
          levels,
        }).then((r) => setShowOnboardingModal(false));
      }
    }
  }, [degreeID]);

  const handleAddDegrees = () => {
    setLoading(true);
    setCreateFailed(false);

    const createDegreeplan = async () => {
      // Need to handle the case where degree plan of same name already exists.
      const res = await fetch("/api/degree/degreeplans", {
        credentials: "include",
        mode: "same-origin",
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCsrf(),
          Accept: "application/json",
        } as HeadersInit,
        body: JSON.stringify({ name: name }),
      });

      if (res.ok) {
        const _new = await res.json();
        if (startingYear && graduationYear) {
          const semesters = interpolateSemesters(
            startingYear.value,
            graduationYear.value
          );
          semesters[TRANSFER_CREDIT_SEMESTER_KEY] = [];
          window.localStorage.setItem(
            getLocalSemestersKey(_new.id),
            JSON.stringify(semesters)
          );
        }
        await postFetcher(`/api/degree/degreeplans/${_new.id}/degrees`, {
          degree_ids: selections.flatMap((s) =>
            s.primary ? [s.primary.value.id] : []
          ),
        });
        if (dualProgram)
          await setDualProgram(
            _new.id,
            dualProgram,
            programSides(dualProgram, selections)
          );
        await placePrograms(
          _new.id,
          selections.map((s) => ({
            degreeId: s.primary?.value.id,
            majorIds: s.additional.map((m) => m.value.id),
            minorIds: (s.minors ?? []).map((m) => m.value.id),
          }))
        );
        setActiveDegreeplan(_new);
        setDegreeID(_new.id);
      } else if (res.status === 409) {
        // Case where degree plan of same name already exists.
        setNameAlreadyExists(true);
        setLoading(false);

        setTimeout(() => {
          setNameAlreadyExists(false);
        }, 5000);
      } else {
        throw new Error(await res.text());
      }
    };

    createDegreeplan().catch((error) => {
      console.error(error);
      setLoading(false);
      setCreateFailed(true);
    });
  };

  const complete =
    yearsInOrder(startingYear, graduationYear) &&
    selections.length > 0 &&
    selections.every((s) => s.primary) &&
    !programError(dualProgram, selections, degrees) &&
    name !== "";

  const getYearOptions = useCallback(() => {
    if (!options)
      return {
        startYears: [],
        gradYears: [],
      };
    const currentYear = Number(options.SEMESTER.substring(0, 4));
    return {
      // Up and down to 5 years
      startYears: [...Array(5).keys()]
        .reverse()
        .map((i) => yearOption(currentYear - i)),
      gradYears: [...Array(6).keys()].map((i) => yearOption(currentYear + i)),
    };
  }, [options]);

  const {
    startYears: startingYearOptions,
    gradYears: graduationYearOptions,
  } = getYearOptions();

  return (
    <Page>
      <Card>
        <ScrollArea>
          <ScrollContent>
            <Header>
              <BackButton type="button" onClick={() => setCurrentPage(0)}>
                <ArrowLeftIcon width={16} height={16} />
                Back
              </BackButton>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <Title>Set up your degree plan</Title>
                <ImportedCourses
                  scrapedCourses={scrapedCourses}
                  courseLevels={courseLevels}
                />
              </div>
            </Header>

            <Body>
              <Section>
                <Field>
                  <FieldLabel htmlFor="plan-name">
                    Plan name
                    <Required />
                  </FieldLabel>
                  <TextInput
                    id="plan-name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g. My Degree Plan"
                    aria-invalid={nameAlreadyExists}
                    aria-describedby={
                      nameAlreadyExists ? "plan-name-error" : undefined
                    }
                  />
                  {nameAlreadyExists && (
                    <FieldError id="plan-name-error" role="alert">
                      A degree plan with this name already exists. Please choose
                      a different name.
                    </FieldError>
                  )}
                  {createFailed && (
                    <FieldError role="alert">
                      Something went wrong setting up your plan. It may already
                      have been created, so check your plans before trying
                      again.
                    </FieldError>
                  )}
                </Field>
                <YearFields
                  idPrefix="onboarding"
                  startOptions={startingYearOptions}
                  graduationOptions={graduationYearOptions}
                  startingYear={startingYear}
                  graduationYear={graduationYear}
                  setStartingYear={setStartingYear}
                  setGraduationYear={(year) => {
                    graduationTouched.current = true;
                    setGraduationYear(year);
                  }}
                  isClearable
                />
              </Section>

              <Section>
                <DualProgramField
                  programs={dualPrograms}
                  isLoading={isLoadingDualPrograms}
                  value={dualProgram}
                  onChange={onDualProgram}
                  selections={selections}
                  degrees={degrees}
                />
              </Section>

              <Section>
                <div>
                  <FieldLabel>
                    Schools &amp; majors
                    <Required />
                  </FieldLabel>
                </div>

                <SchoolsField
                  selections={selections}
                  setSelections={setSelections}
                  degrees={degrees}
                  standaloneMajors={standaloneMajors}
                  minors={minors}
                  isLoadingDegrees={isLoadingDegrees}
                  isLoadingMajors={isLoadingMajors}
                  isLoadingMinors={isLoadingMinors}
                  startYear={startingYear?.value ?? null}
                  dualProgram={dualProgram}
                />
              </Section>
            </Body>
          </ScrollContent>
        </ScrollArea>

        <Footer>
          <NextButton
            onClick={handleAddDegrees}
            disabled={!complete || loading}
          >
            {loading ? <PulseLoader size={8} color="white" /> : "Next"}
          </NextButton>
        </Footer>
      </Card>
    </Page>
  );
}
