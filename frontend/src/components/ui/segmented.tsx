import * as ToggleGroup from "@radix-ui/react-toggle-group";

import { cn } from "@/lib/utils";

interface SegmentedProps<T extends string> {
  value: T;
  onChange: (value: T) => void;
  options: Array<{ value: T; label: string; hint?: string }>;
  label: string;
  disabled?: boolean;
}

/** A single-choice segmented control (keyboard: arrow keys move between options). */
export function Segmented<T extends string>({ value, onChange, options, label, disabled }: SegmentedProps<T>) {
  return (
    <ToggleGroup.Root
      type="single"
      value={value}
      onValueChange={(next) => next && onChange(next as T)}
      aria-label={label}
      disabled={disabled}
      className="inline-flex rounded-md border border-input bg-card p-0.5"
    >
      {options.map((option) => (
        <ToggleGroup.Item
          key={option.value}
          value={option.value}
          title={option.hint}
          className={cn(
            "rounded-[5px] px-3 py-1.5 text-sm font-medium text-muted-foreground transition-colors",
            "hover:text-foreground data-[state=on]:bg-foreground data-[state=on]:text-background",
            "disabled:opacity-50"
          )}
        >
          {option.label}
        </ToggleGroup.Item>
      ))}
    </ToggleGroup.Root>
  );
}
