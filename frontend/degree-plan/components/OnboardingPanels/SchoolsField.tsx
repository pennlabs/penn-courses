import { PlusIcon } from "@radix-ui/react-icons";
import styled from "@emotion/styled";
import { Dispatch, SetStateAction, useMemo, useState } from "react";
import Select, { StylesConfig } from "react-select";
import { DegreeListing, DualProgram, Major, Minor } from "@/types";
import { addRequiredDegrees, openSides } from "@/utils/coordinatedProgram";
import { SchoolSelection } from "@/utils/parseUtils";
import { schoolOptions } from "./SharedComponents";
import { color, Field, FieldLabel, Required, selectStyles, selectStylesFor } from "./onboardingStyles";
import SchoolCard from "./SchoolCard";

const SchoolList = styled.div`
  display: flex;
  flex-direction: column;
  gap: 16px;
`;

// Groups the add button and the school cards; matches the imported-courses box.
const SchoolsBox = styled.div`
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 16px;
  background: #f8f9fb;
  border: 1px solid ${color.border};
  border-radius: 12px;
`;

const RequiredCard = styled.div`
  border: 1.5px solid var(--error-color);
  border-radius: 12px;
  background: #fdf6f6;
  box-shadow: 0 0 0 3px rgba(169, 68, 66, 0.15);
  padding: 20px;
`;

const RequiredHint = styled.p`
  margin: 0;
  font-size: 13px;
  color: var(--error-color);
`;

const AddSchoolButton = styled.button`
  min-height: 52px;
  border: 1.5px dashed var(--primary-color-extra-dark);
  border-radius: 12px;
  background: #ffffff;
  font: inherit;
  font-size: 15px;
  font-weight: 500;
  color: ${color.accent};
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  cursor: pointer;

  &:hover {
    border-color: ${color.accent};
    background: var(--primary-color-light);
  }
`;

// The school picker replaces AddSchoolButton in place, so it takes the button's size and corners.
const addSchoolSelectStyles: StylesConfig<any, boolean> = {
  ...selectStyles,
  control: (provided, state) => ({
    ...selectStyles.control!(provided, state),
    minHeight: 52,
    borderRadius: 12,
  }),
};

type SchoolsFieldProps = {
  selections: SchoolSelection[];
  setSelections: Dispatch<SetStateAction<SchoolSelection[]>>;
  degrees: DegreeListing[] | undefined;
  standaloneMajors: Major[] | undefined;
  minors: Minor[] | undefined;
  // Minors the plan already holds outside these cards.
  unavailableMinorIds?: number[];
  isLoadingDegrees: boolean;
  isLoadingMajors: boolean;
  isLoadingMinors: boolean;
  startYear?: number | null;
  dualProgram?: DualProgram;
};

export default function SchoolsField({
  selections,
  setSelections,
  degrees,
  standaloneMajors,
  minors,
  unavailableMinorIds = [],
  isLoadingDegrees,
  isLoadingMajors,
  isLoadingMinors,
  startYear = null,
  dualProgram,
}: SchoolsFieldProps) {
  const [addingSchool, setAddingSchool] = useState(false);
  const gaps = useMemo(() => openSides(dualProgram, selections), [dualProgram, selections]);
  const gapFor = (selection: SchoolSelection) => {
    const gap = gaps.find((item) =>
      item.schools.some((school) => school.value === selection.school.value)
    );
    if (!gap) return undefined;
    const candidates = selections.filter((item) =>
      gap.schools.some((school) => school.value === item.school.value)
    );
    const dedicated = candidates.filter((item) => item.key?.startsWith("required-") || !item.primary);
    if (dedicated.length && !dedicated.includes(selection)) return undefined;
    return gap;
  };
  const placeholders = gaps.filter(
    (gap) =>
      gap.schools.length > 1 &&
      !selections.some((selection) =>
        gap.schools.some((school) => school.value === selection.school.value)
      )
  );

  const addableSchools = useMemo(
    () =>
      schoolOptions.filter(
        (o) => !selections.some((s) => s.school.value === o.value)
      ),
    [selections]
  );

  return (
    <SchoolsBox>
      {addableSchools.length > 0 &&
        (addingSchool ? (
          <Select
            aria-label="Add a school or program"
            options={addableSchools}
            value={null}
            onChange={(selected) => {
              if (selected)
                setSelections((current) => [
                  { school: selected, primary: null, additional: [] },
                  ...current,
                ]);
              setAddingSchool(false);
            }}
            onMenuClose={() => setAddingSchool(false)}
            autoFocus
            defaultMenuIsOpen
            placeholder="Choose a school or program"
            styles={addSchoolSelectStyles}
            menuPortalTarget={
              typeof document !== "undefined" ? document.body : null
            }
            isLoading={isLoadingDegrees}
          />
        ) : (
          <AddSchoolButton type="button" onClick={() => setAddingSchool(true)}>
            <PlusIcon width={16} height={16} />
            Add a school or program
          </AddSchoolButton>
        ))}

      {placeholders.map((gap) => (
        <RequiredCard key={gap.side}>
          <Field>
            <FieldLabel htmlFor={`required-${gap.side}`}>
              School
              <Required />
            </FieldLabel>
            <Select
              inputId={`required-${gap.side}`}
              aria-label="Required school"
              aria-invalid
              options={gap.schools}
              value={null}
              onChange={(selected) => {
                if (!selected || !dualProgram) return;
                setSelections((current) =>
                  addRequiredDegrees(
                    dualProgram,
                    [
                      {
                        key: `required-${dualProgram.code}-${gap.side}`,
                        school: selected,
                        primary: null,
                        additional: [],
                      },
                      ...current,
                    ],
                    degrees,
                    startYear
                  )
                );
              }}
              placeholder="Choose a school"
              styles={selectStylesFor(true)}
              menuPortalTarget={typeof document !== "undefined" ? document.body : null}
            />
            <RequiredHint>
              Required{dualProgram ? ` for ${dualProgram.name}` : ""}.
            </RequiredHint>
          </Field>
        </RequiredCard>
      ))}

      {selections.length > 0 && (
        <SchoolList role="region" aria-label="Your schools">
          {selections.map((selection) => {
            const gap = gapFor(selection);
            const majorCode = selection.primary?.value.major ?? selection.presetMajor ?? "";
            const allowed = gap?.majors ?? [];
            const majorOk = majorCode !== "" && (!allowed.length || allowed.includes(majorCode));
            return (
            <SchoolCard
              key={selection.key ?? selection.school.value}
              majorInvalid={Boolean(gap) && !majorOk}
              concentrationInvalid={Boolean(gap) && majorOk && !selection.primary}
              allowedMajors={gap && allowed.length ? allowed : undefined}
              selection={selection}
              degrees={degrees}
              standaloneMajors={standaloneMajors}
              minors={
                // A plan holds each minor under one degree, so one chosen elsewhere isn't offered.
                minors?.filter(
                  (minor) =>
                    !unavailableMinorIds.includes(minor.id) &&
                    !selections.some(
                      (s) =>
                        s !== selection && s.minors?.some((m) => m.value.id === minor.id)
                    )
                )
              }
              isLoadingDegrees={isLoadingDegrees}
              isLoadingMajors={isLoadingMajors}
              isLoadingMinors={isLoadingMinors}
              startYear={startYear}
              onChange={(changes) =>
                setSelections((current) =>
                  current.map((s) =>
                    s === selection ? { ...s, ...changes } : s
                  )
                )
              }
              onRemove={() =>
                setSelections((current) =>
                  current.filter((s) => s !== selection)
                )
              }
            />
            );
          })}
        </SchoolList>
      )}
    </SchoolsBox>
  );
}
