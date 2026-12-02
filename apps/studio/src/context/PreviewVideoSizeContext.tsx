import { createContext, useContext } from "react";

export type PreviewVideoSizeApi = {
  /** Aspect-locked size patch for PreviewVideo canvas chrome (does not dirty render). */
  patchSize: (nodeId: string, width: number, height: number) => void;
  /** Select active playlist clip on PreviewVideo (multi-take review). */
  setClipIndex: (nodeId: string, index: number) => void;
};

export const PreviewVideoSizeContext = createContext<PreviewVideoSizeApi>({
  patchSize: () => {},
  setClipIndex: () => {},
});

export function usePreviewVideoSize(): PreviewVideoSizeApi {
  return useContext(PreviewVideoSizeContext);
}
