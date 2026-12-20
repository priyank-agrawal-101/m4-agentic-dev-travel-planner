import { readFile, writeFile } from "node:fs/promises";
import openapiTS, { astToString } from "openapi-typescript";

const document = JSON.parse(
  await readFile(
    new URL("../../contracts/openapi.json", import.meta.url),
    "utf8",
  ),
);
const files = [
  ["contracts.ts", astToString(await openapiTS(document))],
  [
    "schemas.json",
    JSON.stringify(
      {
        $schema: "https://json-schema.org/draft/2020-12/schema",
        components: document.components,
      },
      null,
      2,
    ) + "\n",
  ],
];
for (const [name, content] of files) {
  const destination = new URL(`../src/lib/generated/${name}`, import.meta.url);
  if (process.argv.includes("--check")) {
    if ((await readFile(destination, "utf8").catch(() => "")) !== content)
      throw new Error(`Contract drift: regenerate ${name}`);
  } else await writeFile(destination, content);
}
console.log(
  process.argv.includes("--check")
    ? "Frontend contracts are current."
    : "Generated frontend contracts from backend OpenAPI.",
);
