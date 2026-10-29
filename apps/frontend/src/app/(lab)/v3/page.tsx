import type { Metadata } from "next";

import Poster from "./Poster";
import { COPY } from "./copy";

export const metadata: Metadata = COPY.en.meta;

export default function PosterPage() {
  return <Poster lang="en" />;
}
