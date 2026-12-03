import { Anchor, Badge, Button, Group, Modal, Paper, Stack, Text, Title } from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { IconChevronRight, IconFolders, IconPlus } from "@tabler/icons-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  createLibraryMutation,
  getPathTemplateSchemaOptions,
  listLibrariesOptions,
  listLibrariesQueryKey,
  updateLibraryMutation,
} from "@/client/@tanstack/react-query.gen";
import type { LibraryResponse } from "@/client/types.gen";
import { LibraryActionButtons } from "@/components/library/library-actions";
import {
  LIBRARY_AUTOMATION_BADGE_COLOR,
  LIBRARY_FORM_MODAL_SIZE,
  emptyLibraryForm,
  libraryFormFromResponse,
  LibraryFormFields,
  libraryFormToCreateBody,
  libraryFormToUpdateBody,
  type LibraryFormState,
} from "@/components/library/library-form";
import { extractErrorMessage } from "@/lib/api-error";

export const Route = createFileRoute("/libraries/")({ component: LibrariesPage });

function LibraryCard({ library, onEdit }: { library: LibraryResponse; onEdit: () => void }) {
  const { t } = useTranslation(["library", "common"]);
  const navigate = useNavigate();
  const open = () =>
    void navigate({ to: "/libraries/$libraryId", params: { libraryId: String(library.id) } });

  return (
    <Paper
      withBorder
      radius="md"
      p="md"
      onClick={open}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          open();
        }
      }}
      role="button"
      tabIndex={0}
      aria-label={t("openDetailAria", { name: library.name })}
      style={{ cursor: "pointer" }}
      className="library-card"
    >
      <Group justify="space-between" wrap="wrap" align="flex-start">
        <Group gap="sm" align="flex-start" style={{ minWidth: 0 }}>
          <IconFolders size={22} style={{ marginTop: 2, flexShrink: 0 }} />
          <div style={{ minWidth: 0 }}>
            <Group gap="xs">
              <Link
                to="/libraries/$libraryId"
                params={{ libraryId: String(library.id) }}
                style={{ textDecoration: "none" }}
              >
                <Anchor component="span" underline="hover" fw={600} c="inherit">
                  {library.name}
                </Anchor>
              </Link>
              <Badge
                size="xs"
                color={LIBRARY_AUTOMATION_BADGE_COLOR[library.automation]}
                variant="light"
              >
                {t(`automation.${library.automation}`)}
              </Badge>
              <Badge size="xs" variant="light">
                {library.recursive ? t("recursive") : t("nonRecursive")}
              </Badge>
            </Group>
            <Text size="xs" c="dimmed" ff="monospace" truncate="end">
              {library.path}
            </Text>
          </div>
        </Group>

        <Group gap="xs" wrap="nowrap" align="center" onClick={(event) => event.stopPropagation()}>
          <LibraryActionButtons library={library} onConfigure={onEdit} />
          <IconChevronRight size={18} opacity={0.45} aria-hidden />
        </Group>
      </Group>
    </Paper>
  );
}

function LibrariesPage() {
  const { t } = useTranslation(["library", "common"]);
  const queryClient = useQueryClient();
  const { data, isLoading } = useQuery(listLibrariesOptions());
  // 新建表单的初值取自服务端路径模板 schema; 没取到时才回退到前端默认值.
  const schemaQuery = useQuery(getPathTemplateSchemaOptions());
  const schema = schemaQuery.data ?? null;

  const [createOpen, setCreateOpen] = useState(false);
  const [createForm, setCreateForm] = useState<LibraryFormState>(() => emptyLibraryForm());
  const [editing, setEditing] = useState<LibraryResponse | null>(null);
  const [editForm, setEditForm] = useState<LibraryFormState>(() => emptyLibraryForm());

  /** 每次打开新建弹窗时按当前 schema 重建初值, 免得用上上次留下的空壳或旧默认值. */
  function openCreate() {
    setCreateForm(emptyLibraryForm(schema));
    setCreateOpen(true);
  }

  const invalidate = () =>
    void queryClient.invalidateQueries({ queryKey: listLibrariesQueryKey() });

  const createMutation = useMutation({
    ...createLibraryMutation(),
    onSuccess: () => {
      notifications.show({ message: t("common:toast.watchPathAdded"), color: "blue" });
      setCreateOpen(false);
      setCreateForm(emptyLibraryForm(schema));
      invalidate();
    },
    onError: (err) =>
      notifications.show({
        message: extractErrorMessage(err, t("common:toast.operationFailed")),
        color: "red",
      }),
  });
  const updateMutation = useMutation({
    ...updateLibraryMutation(),
    onSuccess: () => {
      notifications.show({ message: t("common:toast.watchPathUpdated"), color: "blue" });
      setEditing(null);
      invalidate();
    },
    onError: (err) =>
      notifications.show({
        message: extractErrorMessage(err, t("common:toast.operationFailed")),
        color: "red",
      }),
  });

  function submitCreate() {
    createMutation.mutate({
      body: libraryFormToCreateBody(createForm),
    });
  }

  function submitEdit() {
    if (!editing) return;
    updateMutation.mutate({
      path: { library_id: editing.id },
      body: libraryFormToUpdateBody(editForm),
    });
  }

  return (
    <Stack gap="md">
      <Group justify="space-between">
        <Stack gap={2}>
          <Title order={2}>{t("title")}</Title>
          <Text size="sm" c="dimmed">
            {t("openHint")}
          </Text>
        </Stack>
        <Button
          leftSection={<IconPlus size={16} />}
          loading={schemaQuery.isPending}
          onClick={openCreate}
        >
          {t("common:actions.add")}
        </Button>
      </Group>

      {!isLoading && (data?.items.length ?? 0) === 0 && (
        <Text c="dimmed" size="sm" ta="center" py="xl">
          {t("emptyList")}
        </Text>
      )}

      <Stack gap="sm">
        {(data?.items ?? []).map((lib) => (
          <LibraryCard
            key={lib.id}
            library={lib}
            onEdit={() => {
              setEditing(lib);
              setEditForm(libraryFormFromResponse(lib));
            }}
          />
        ))}
      </Stack>

      <Modal
        opened={createOpen}
        onClose={() => setCreateOpen(false)}
        title={t("common:actions.add")}
        size={LIBRARY_FORM_MODAL_SIZE}
        centered
      >
        <Stack gap="md">
          <LibraryFormFields value={createForm} onChange={setCreateForm} showCreateOnly />
          <Group justify="flex-end">
            <Button variant="default" onClick={() => setCreateOpen(false)}>
              {t("common:actions.cancel")}
            </Button>
            <Button
              loading={createMutation.isPending}
              disabled={!createForm.path.trim() || !createForm.video_template.trim()}
              onClick={submitCreate}
            >
              {createMutation.isPending ? t("common:actions.saving") : t("common:actions.save")}
            </Button>
          </Group>
        </Stack>
      </Modal>

      <Modal
        opened={editing != null}
        onClose={() => setEditing(null)}
        title={t("configureLibrary")}
        size={LIBRARY_FORM_MODAL_SIZE}
        centered
      >
        <Stack gap="md">
          <LibraryFormFields value={editForm} onChange={setEditForm} showCreateOnly={false} />
          <Group justify="flex-end">
            <Button variant="default" onClick={() => setEditing(null)}>
              {t("common:actions.cancel")}
            </Button>
            <Button
              loading={updateMutation.isPending}
              disabled={!editForm.video_template.trim()}
              onClick={submitEdit}
            >
              {updateMutation.isPending ? t("common:actions.saving") : t("common:actions.save")}
            </Button>
          </Group>
        </Stack>
      </Modal>
    </Stack>
  );
}
