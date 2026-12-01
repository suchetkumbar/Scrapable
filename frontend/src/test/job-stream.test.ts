import { afterEach, describe, expect, it, vi } from "vitest";

import { followJob } from "@/lib/api/job-stream";
import type { ScrapeJobStatus } from "@/lib/api/types";
import { jobPayload, json, mockApi } from "./fixtures";

type Listener = (event: MessageEvent<string>) => void;

/** A controllable stand-in for the browser's EventSource. */
class FakeEventSource {
  static instances: FakeEventSource[] = [];
  readonly url: string;
  closed = false;
  onerror: (() => void) | null = null;
  private listeners = new Map<string, Listener[]>();

  constructor(url: string) {
    this.url = url;
    FakeEventSource.instances.push(this);
  }

  addEventListener(type: string, listener: Listener) {
    this.listeners.set(type, [...(this.listeners.get(type) ?? []), listener]);
  }

  emit(type: string, data: unknown) {
    for (const listener of this.listeners.get(type) ?? []) {
      listener(new MessageEvent(type, { data: JSON.stringify(data) }));
    }
  }

  fail() {
    this.onerror?.();
  }

  close() {
    this.closed = true;
  }
}

const install = () => {
  FakeEventSource.instances = [];
  vi.stubGlobal("EventSource", FakeEventSource);
};

afterEach(() => vi.unstubAllGlobals());

describe("followJob", () => {
  it("streams statuses until the job is terminal", async () => {
    install();
    const seen: string[] = [];
    const done = followJob("job-123", {
      onStatus: (status) => seen.push(status.state),
      signal: new AbortController().signal,
    });

    const source = FakeEventSource.instances[0];
    expect(source.url).toBe("/api/scrape/jobs/job-123/events");
    source.emit("status", jobPayload("queued"));
    source.emit("status", jobPayload("running"));
    source.emit("status", jobPayload("completed"));

    const final: ScrapeJobStatus = await done;
    expect(final.state).toBe("completed");
    expect(seen).toEqual(["queued", "running", "completed"]);
    expect(source.closed).toBe(true);
  });

  it("falls back to polling when the stream keeps failing", async () => {
    install();
    mockApi({ "GET /scrape/jobs/job-123": () => json(jobPayload("completed")) });
    const done = followJob("job-123", { onStatus: () => {}, signal: new AbortController().signal });

    const source = FakeEventSource.instances[0];
    source.fail();
    source.fail();
    source.fail();

    expect((await done).state).toBe("completed");
    expect(source.closed).toBe(true);
  });

  it("tolerates transient stream errors", async () => {
    install();
    const done = followJob("job-123", { onStatus: () => {}, signal: new AbortController().signal });
    const source = FakeEventSource.instances[0];
    source.fail();
    source.fail();
    source.emit("status", jobPayload("running"));
    source.fail();
    source.fail();
    source.emit("status", jobPayload("cancelled"));

    expect((await done).state).toBe("cancelled");
  });

  it("stops when aborted", async () => {
    install();
    const controller = new AbortController();
    const done = followJob("job-123", { onStatus: () => {}, signal: controller.signal });
    controller.abort();

    await expect(done).rejects.toMatchObject({ name: "AbortError" });
    expect(FakeEventSource.instances[0].closed).toBe(true);
  });
});
