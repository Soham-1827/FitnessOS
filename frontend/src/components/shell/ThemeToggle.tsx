"use client";

import { Moon, Sun } from "lucide-react";
import { useState } from "react";
import { IconButton } from "@/components/ui/IconButton";
import { applyTheme, type Theme } from "@/lib/theme";

export function ThemeToggle({ initialTheme }: { initialTheme: Theme }) {
  const [theme, setTheme] = useState(initialTheme);
  const next: Theme = theme === "dark" ? "light" : "dark";
  return (
    <IconButton
      icon={theme === "dark" ? Sun : Moon}
      label={`Use ${next} theme`}
      // The glyph, not its hit area, lines up with the column edge.
      className="-mr-3.5 lg:-mr-2"
      onClick={() => {
        applyTheme(next);
        setTheme(next);
      }}
    />
  );
}
