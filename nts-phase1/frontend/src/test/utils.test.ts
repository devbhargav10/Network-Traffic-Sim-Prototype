import { describe, expect, it } from "vitest";

import { validateLabIPv4, validateMac } from "@/lib/utils";

describe("validateLabIPv4", () => {
  it.each(["10.66.1.1", "172.16.0.5", "172.31.255.254", "192.168.250.11"])("accepts %s", (ip) => {
    expect(validateLabIPv4(ip)).toBeNull();
  });
  it.each([
    ["8.8.8.8", /private/],
    ["172.32.0.1", /private/],
    ["224.0.0.1", /Multicast/],
    ["255.255.255.255", /Broadcast/],
    ["0.0.0.0", /Unspecified/],
    ["127.0.0.1", /Loopback/],
    ["169.254.1.1", /Link-local/],
    ["10.0.0.0/24", /CIDR/],
    ["10.0.0.256", /valid/],
    ["abc", /valid/],
    ["", /required/],
  ])("rejects %s", (ip, msg) => {
    expect(validateLabIPv4(ip)).toMatch(msg);
  });
});

describe("validateMac", () => {
  it("accepts unicast", () => expect(validateMac("02:4E:54:00:00:01")).toBeNull());
  it("rejects multicast and malformed", () => {
    expect(validateMac("01:00:5E:00:00:01")).toMatch(/Multicast/);
    expect(validateMac("zz")).toMatch(/Invalid/);
  });
});
