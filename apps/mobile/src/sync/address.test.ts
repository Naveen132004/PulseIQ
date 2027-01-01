import assert from "node:assert/strict";
import { test } from "node:test";

import { serverAddress } from "./address.ts";

test("an address is tidied", () => {
  assert.equal(serverAddress(" PulseIQ.example/app "), "https://pulseiq.example");
  assert.equal(serverAddress("https://pulseiq.example:8443/"), "https://pulseiq.example:8443");
  assert.equal(serverAddress("10.0.2.2:8000"), "http://10.0.2.2:8000");
});

test("unencrypted addresses work only on the home network", () => {
  assert.throws(() => serverAddress("http://pulseiq.example"), /https/);
  assert.throws(() => serverAddress("http://10.0.2.2.evil.example"), /https/);
  assert.throws(() => serverAddress("http://user@10.0.2.2"));
  assert.equal(serverAddress("http://192.168.1.5:8000"), "http://192.168.1.5:8000");
});

test("something that isn't an address is refused", () => {
  for (const wrong of ["", "two words", "ftp://x.example"]) assert.throws(() => serverAddress(wrong));
});
