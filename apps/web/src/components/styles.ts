const buttonStyles = {
  primary: "bg-teal text-white hover:bg-teal-dark",
  secondary: "border border-line bg-surface text-navy hover:bg-canvas",
  danger: "border border-critical text-critical hover:bg-critical hover:text-white",
};

export type ButtonVariant = keyof typeof buttonStyles;

export const buttonClass = (variant: ButtonVariant = "primary") =>
  `inline-block rounded-md px-4 py-2 font-medium disabled:opacity-60 ${buttonStyles[variant]}`;

export const linkButton = "rounded px-2 py-1 text-teal underline disabled:opacity-60";
