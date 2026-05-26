"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft } from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TemplateBuilder } from "@/components/templates/TemplateBuilder";
import { api } from "@/lib/api";
import type { TemplateRow } from "@/lib/whatsapp-templates";

export default function EditTemplatePage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = String(params?.id ?? "");
  const template = useQuery({
    enabled: !!id,
    queryKey: ["template", id],
    queryFn: () => api.get<TemplateRow>(`/api/v1/templates/${id}`),
  });

  return (
    <>
      <PageHeader
        title={template.data ? `Edit · ${template.data.template_name}` : "Edit template"}
        description="Editing here updates the local draft. Submit to Meta to re-trigger their review."
        actions={
          <Link href="/console/templates">
            <Button variant="outline">
              <ChevronLeft className="h-4 w-4" />Back to templates
            </Button>
          </Link>
        }
      />
      {template.isLoading && <Card>Loading template…</Card>}
      {template.isError && <Card className="border-rose-200 bg-rose-50 text-rose-700">Could not load template.</Card>}
      {template.data && (
        <TemplateBuilder mode="edit" initial={template.data} onSaved={() => router.push("/console/templates")} />
      )}
    </>
  );
}
