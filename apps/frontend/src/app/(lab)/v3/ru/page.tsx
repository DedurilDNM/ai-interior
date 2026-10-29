import type { Metadata } from "next";

import Poster from "../Poster";
import { COPY } from "../copy";

export const metadata: Metadata = COPY.ru.meta;

export default function PosterPageRu() {
  return <Poster lang="ru" />;
}
