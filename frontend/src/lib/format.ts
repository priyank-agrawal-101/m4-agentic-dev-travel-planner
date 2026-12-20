export function money(value: string | number) {
  return `AED ${new Intl.NumberFormat("en", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(value))}`;
}
export function humanize(value: string) {
  return value
    .replace(/[_.]/g, " ")
    .toLowerCase()
    .replace(/^./, (c) => c.toUpperCase());
}
export function clock(value: string) {
  return value.slice(0, 5);
}
export function date(value?: string | null) {
  return value
    ? new Intl.DateTimeFormat("en", {
        dateStyle: "medium",
        timeZone: "Asia/Dubai",
      }).format(new Date(value))
    : "Not supplied";
}
export function safeUrl(value?: string | null) {
  try {
    const url = new URL(value ?? "");
    return ["http:", "https:"].includes(url.protocol) ? url.href : undefined;
  } catch {
    return undefined;
  }
}
