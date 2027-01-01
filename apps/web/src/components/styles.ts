const buttonStyles = {
  primary: "bg-leaf text-white hover:bg-leaf-dark",
  secondary: "bg-mint text-leaf-dark hover:bg-line",
  danger: "border border-critical text-critical hover:bg-critical hover:text-white",
  bright: "bg-marigold text-ink hover:bg-white",
  ghost: "border border-white/50 text-white hover:bg-white hover:text-theatre",
};

export type ButtonVariant = keyof typeof buttonStyles;

export const buttonClass = (variant: ButtonVariant = "primary") =>
  `inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 py-2 font-semibold transition-colors disabled:opacity-60 ${buttonStyles[variant]}`;

export const linkButton =
  "rounded px-2 py-1 font-medium text-leaf underline underline-offset-4 hover:text-leaf-dark disabled:opacity-60";

export const linkClass = "font-medium text-leaf underline underline-offset-4 hover:text-leaf-dark";
