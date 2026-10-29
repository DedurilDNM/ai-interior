import { Martian_Mono } from "next/font/google";

import VersionBar from "@/components/lab/VersionBar";

const labMono = Martian_Mono({ subsets: ["cyrillic", "latin"], variable: "--font-lab", display: "swap" });

export default function LabLayout({ children }: { children: React.ReactNode }) {
  return (
    <div lang="en" className={labMono.variable}>
      <VersionBar />
      {children}
    </div>
  );
}
