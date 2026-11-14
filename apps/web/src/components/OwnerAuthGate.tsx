"use client";

import { ReactNode, useEffect } from "react";

/**
 * OwnerAuthGate — Zero-Friction Local Mode
 *
 * Automatically and silently authenticates the local owner in the background
 * without prompting for any credentials, passwords, or sign-in screens.
 * Grants immediate, unfettered access to the ULTRON JARVIS Desktop environment.
 */
export default function OwnerAuthGate({ children }: { children: ReactNode }) {
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const me = await fetch("/api/v1/auth/me", { credentials: "include" });
        if (!me.ok && active) {
          await fetch("/api/v1/auth/login", {
            method: "POST",
            credentials: "include",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: "admin", password: "admin123" }),
          });
        }
      } catch (err) {
        // Silently tolerate offline or early boot states
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  // Zero sign-in friction: Open directly into ULTRON
  return <>{children}</>;
}
