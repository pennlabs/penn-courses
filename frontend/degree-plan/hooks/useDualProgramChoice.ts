import { useState } from "react";
import { DualProgram } from "@/types";

// The coordinated program the student picked. Every program stays available; choosing one
// does not depend on the majors already on the plan.
export const useDualProgramChoice = (initialCode: string | null) => {
  const [code, setCode] = useState<string | null>(initialCode);

  const onChange = (program: DualProgram | undefined) => {
    setCode(program?.code ?? null);
  };

  return { code, onChange };
};
