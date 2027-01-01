import "@testing-library/jest-dom/vitest";

import { configure } from "@testing-library/react";

// The first test that opens a page also waits for its code.
configure({ asyncUtilTimeout: 5_000 });

// A test that forgot a fake answer, or one that has ended, must never reach a real server.
globalThis.fetch = () => Promise.reject(new TypeError("No network in tests"));
