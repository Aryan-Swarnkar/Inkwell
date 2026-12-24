"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useRef } from "react";

import { clearSession } from "@/lib/session";

export function SessionSignOutSync() {
  const { isSignedIn } = useAuth();
  const wasSignedIn = useRef(false);

  useEffect(() => {
    if (isSignedIn === undefined) {
      return;
    }

    if (wasSignedIn.current && !isSignedIn) {
      // Sign-out must also clear the FastAPI cookie so the account id does
      // not persist after Clerk has ended the session.
      void clearSession().catch(() => undefined);
    }

    wasSignedIn.current = isSignedIn;
  }, [isSignedIn]);

  return null;
}
