import { Button } from "@/components/ui/button";

export function Navbar() {
  return (
    <header className="border-b border-border bg-background">
      <div className="mx-auto flex h-14 w-full max-w-6xl items-center justify-between px-6">
        <span className="font-display text-xl font-bold text-foreground">
          Inkwell
        </span>
        <Button
          type="button"
          variant="outline"
          disabled
          className="rounded-md px-3"
        >
          Sign in
        </Button>
      </div>
    </header>
  );
}
