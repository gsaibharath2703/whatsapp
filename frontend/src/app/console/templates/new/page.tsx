"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChevronLeft } from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { TemplateBuilder } from "@/components/templates/TemplateBuilder";

export default function NewTemplatePage() {
  const router = useRouter();
  return (
    <>
      <PageHeader
        eyebrow="Templates"
        title="Create new template"
        description="Standard or carousel templates with header media, variables, examples, and buttons. Variables look like {{1}}."
        actions={
          <Link href="/console/templates">
            <Button variant="outline">
              <ChevronLeft className="h-4 w-4" />Back
            </Button>
          </Link>
        }
      />
      <TemplateBuilder mode="create" onSaved={() => router.push("/console/templates")} />
    </>
  );
}
