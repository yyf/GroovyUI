import { afterEach, describe, expect, it, vi } from "vitest";
import { attachTransportVideoSync } from "./transportVideoSync";

class FakeMedia extends EventTarget {
  currentTime = 0;
  paused = true;
  ended = false;
  muted = false;
  play = vi.fn(async () => {
    this.paused = false;
  });
  pause = vi.fn(() => {
    this.paused = true;
  });
}

describe("attachTransportVideoSync", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("plays and seeks only the selected node's muted video with the transport clock", () => {
    const audio = new FakeMedia();
    const selectedVideo = new FakeMedia();
    const otherVideo = new FakeMedia();
    audio.currentTime = 1.5;

    const selectedRoot = {
      querySelectorAll: (sel: string) =>
        sel === ".groovy-node__video-player"
          ? ([selectedVideo] as unknown as NodeListOf<Element>)
          : ([] as unknown as NodeListOf<Element>),
    };

    vi.stubGlobal("document", {
      querySelector: (sel: string) => {
        if (sel === ".transport__audio") return audio;
        if (sel.includes('data-id="pv-selected"')) return selectedRoot;
        return null;
      },
      querySelectorAll: (sel: string) =>
        sel === ".groovy-node__video-player"
          ? ([selectedVideo, otherVideo] as unknown as NodeListOf<Element>)
          : ([] as unknown as NodeListOf<Element>),
    });
    vi.stubGlobal("requestAnimationFrame", (_cb: FrameRequestCallback) => {
      return 0 as unknown as number;
    });
    vi.stubGlobal("cancelAnimationFrame", () => {});

    const detach = attachTransportVideoSync({ selectedNodeId: "pv-selected" });

    audio.paused = false;
    audio.dispatchEvent(new Event("play"));
    expect(selectedVideo.muted).toBe(true);
    expect(selectedVideo.currentTime).toBe(1.5);
    expect(selectedVideo.play).toHaveBeenCalled();
    expect(otherVideo.play).not.toHaveBeenCalled();
    expect(otherVideo.pause).toHaveBeenCalled();

    audio.currentTime = 3.25;
    audio.dispatchEvent(new Event("seeked"));
    expect(selectedVideo.currentTime).toBe(3.25);

    audio.paused = true;
    audio.dispatchEvent(new Event("pause"));
    expect(selectedVideo.pause).toHaveBeenCalled();

    detach();
  });

  it("does not drive any PreviewVideo when selection has no video node", () => {
    const audio = new FakeMedia();
    const video = new FakeMedia();
    audio.currentTime = 0.5;

    vi.stubGlobal("document", {
      querySelector: (sel: string) => (sel === ".transport__audio" ? audio : null),
      querySelectorAll: (sel: string) =>
        sel === ".groovy-node__video-player"
          ? ([video] as unknown as NodeListOf<Element>)
          : ([] as unknown as NodeListOf<Element>),
    });
    vi.stubGlobal("requestAnimationFrame", () => 0 as unknown as number);
    vi.stubGlobal("cancelAnimationFrame", () => {});

    const detach = attachTransportVideoSync({ selectedNodeId: "preview-audio" });
    audio.paused = false;
    audio.dispatchEvent(new Event("play"));
    expect(video.play).not.toHaveBeenCalled();
    expect(video.pause).toHaveBeenCalled();
    detach();
  });
});
