import Ajv from "ajv/dist/2020";
import addFormats from "ajv-formats";
import type { ValidateFunction } from "ajv";
import type { components } from "./generated/contracts";
import schemaDocument from "./generated/schemas.json";

export type Schemas = components["schemas"];
export type PlanningResult = Schemas["PlanningResult"];
export type RunStatus = Schemas["RunStatusResponse"];
export type ExecutionEvent = Schemas["ExecutionEvent"];
export type StartRequest = Schemas["StartRunRequest"];
export type ClarificationRequest = Schemas["ClarificationRequest"];
export type Interest = Schemas["Interest"];
export type Evidence = Schemas["EvidenceMetadata"];
export type Source = Schemas["SourceReference"];

const ajv = new Ajv({ strict: false, allErrors: false });
addFormats(ajv);
ajv.addFormat("time", /^\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?$/);
const validators = new Map<string, ValidateFunction>();

export function parseDto<N extends keyof Schemas>(
  name: N,
  value: unknown,
): Schemas[N] {
  let validate = validators.get(name);
  if (!validate) {
    validate = ajv.compile({
      ...schemaDocument,
      $ref: `#/components/schemas/${name}`,
    });
    validators.set(name, validate);
  }
  if (!validate(value)) throw new Error(`Invalid ${name} contract`);
  return value as Schemas[N];
}

export const uuidPattern =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
