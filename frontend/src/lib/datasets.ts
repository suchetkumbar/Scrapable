import type { Dataset, RecipeInput } from "@/lib/api/types";
import { hostname } from "@/lib/format";

/** Router state for /recipes/new: a recipe to start from and a page to test it on. */
export interface RecipeDraftState {
  draft: RecipeInput;
  testUrl?: string;
}

export function rowMatches(row: Dataset["rows"][number], query: string): boolean {
  const needle = query.trim().toLowerCase();
  if (!needle) return true;
  return Object.values(row).some((value) =>
    (Array.isArray(value) ? value : [value ?? ""]).some((item) => item.toLowerCase().includes(needle))
  );
}

/** Turns a dataset with selectors (detected list or recipe output) into an editable recipe. */
export function draftFromDataset(dataset: Dataset, pageUrl: string): RecipeInput {
  const site = hostname(pageUrl);
  return {
    name: `${dataset.label} on ${site}`,
    description: "",
    site,
    itemSelector: dataset.itemSelector ?? "",
    fields: dataset.columns.map((column) => ({
      name: column.label,
      selector: column.selector ?? "",
      attribute: column.attribute,
      multiple: column.multiple,
    })),
  };
}
