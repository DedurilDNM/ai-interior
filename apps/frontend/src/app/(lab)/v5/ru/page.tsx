import type { Metadata } from "next";

import { COPY } from "../copy";
import DrawingSet from "../DrawingSet";

export const metadata: Metadata = COPY.ru.meta;

export default function DrawingSetPageRu() {
  return <DrawingSet lang="ru" />;
}
