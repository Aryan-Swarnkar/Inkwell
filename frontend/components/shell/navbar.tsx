import { Show, UserButton } from "@clerk/nextjs";
import Link from "next/link";
import { Suspense } from "react";

import { Button } from "@/components/ui/button";

export function Navbar() {
  return (
    <header className="border-b border-border bg-background">
      <div className="mx-auto flex h-14 w-full max-w-6xl items-center justify-between px-6">
        <span className="font-display text-xl font-bold text-foreground">
          Inkwell
        </span>
        <Suspense fallback={null}>
          <Show when="signed-out">
            <Button asChild variant="outline" className="rounded-md px-3">
              <Link href="/sign-in">Sign in</Link>
            </Button>
          </Show>
          <Show when="signed-in">
            <UserButton />
          </Show>
        </Suspense>
      </div>
    </header>
  );
}
