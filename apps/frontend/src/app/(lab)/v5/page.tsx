import type { Metadata } from "next";

import { COPY } from "./copy";
import DrawingSet from "./DrawingSet";

export const metadata: Metadata = COPY.en.meta;

export default function DrawingSetPage() {
  return <DrawingSet lang="en" />;
}
