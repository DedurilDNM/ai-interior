import type { Metadata } from "next";

import AllVersions from "@/components/lab/AllVersions";

export const metadata: Metadata = {
  title: "AXON — all five directions",
};

export default function AllPage() {
  return <AllVersions />;
}
