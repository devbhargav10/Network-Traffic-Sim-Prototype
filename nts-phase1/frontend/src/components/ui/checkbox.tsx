import * as React from "react";

import { cn } from "@/lib/utils";

export const Checkbox = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(({ className, ...props }, ref) => (
  <input
    ref={ref}
    type="checkbox"
    className={cn("h-4 w-4 cursor-pointer rounded border-line bg-bg accent-[#4FD8C4] focus-visible:ring-2 focus-visible:ring-accent/50", className)}
    {...props}
  />
));
Checkbox.displayName = "Checkbox";
