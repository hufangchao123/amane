import { createFileRoute } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import { OpsPageShell } from "@/components/ops/page-shell";
import { SubtitleManageView } from "@/features/subtitles/manage-view";

export const Route = createFileRoute("/subtitles_/manage")({
  component: SubtitleManagePage,
});

function SubtitleManagePage() {
  const { t } = useTranslation("ops");
  return (
    <OpsPageShell
      title={t("subtitles.manage.title")}
      hint={t("subtitles.manage.hint")}
      settingsSection="subtitles"
    >
      <SubtitleManageView />
    </OpsPageShell>
  );
}
