import {
  Alert,
  Anchor,
  Badge,
  Button,
  Center,
  Group,
  Loader,
  Pagination,
  Select,
  Stack,
  Table,
  Text,
  Tooltip,
} from "@mantine/core";
import { IconAlertCircle, IconFolder, IconSubtitles } from "@tabler/icons-react";
import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { listLibrariesOptions, subtitleInventoryOptions } from "@/client/@tanstack/react-query.gen";
import { SubtitleFilesDialog } from "@/components/library/subtitle-files-dialog";
import { extractErrorMessage } from "@/lib/api-error";
import { formatDateTime, formatFileSize } from "@/lib/utils";

/** 一页最多 50 个视频, 与后端 `le=50` 对齐; 默认 20 是为了少扫目录. */
const PAGE_SIZE = 20;

/** 空值占位符: 与列表页一致. */
const EMPTY = "—";

const FILTERS = ["all", "with", "without"] as const;
type Filter = (typeof FILTERS)[number];

interface ManageTarget {
  id: number;
  name: string;
}

/** 字幕管理页: 按库列出视频与它旁边的字幕, 上传/下载/删除都在行尾的「管理」里. */
export function SubtitleManageView() {
  const { t, i18n } = useTranslation(["ops", "library"]);
  const locale = i18n.language;
  const librariesQuery = useQuery(listLibrariesOptions());
  const [libraryId, setLibraryId] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [page, setPage] = useState(1);
  const [target, setTarget] = useState<ManageTarget | null>(null);

  const libraries = librariesQuery.data?.items ?? [];
  // 没手选库时落到第一个库: 进来就有东西看, 也不用在 effect 里补状态
  const activeLibraryId =
    libraryId ?? (libraries[0]?.id !== undefined ? String(libraries[0].id) : null);

  const inventoryQuery = useQuery({
    ...subtitleInventoryOptions({
      query: {
        library_id: Number(activeLibraryId ?? 0),
        filter,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
      },
    }),
    enabled: activeLibraryId !== null,
  });

  const pages = useMemo(() => {
    const total = inventoryQuery.data?.total ?? 0;
    return Math.max(1, Math.ceil(total / PAGE_SIZE));
  }, [inventoryQuery.data?.total]);

  if (librariesQuery.isError) {
    return (
      <Alert color="red" icon={<IconAlertCircle size={16} />} title={t("library:loadFailed")}>
        {extractErrorMessage(librariesQuery.error, t("library:loadFailed"))}
      </Alert>
    );
  }

  if (librariesQuery.isLoading) {
    return (
      <Center h={160}>
        <Loader size="sm" />
      </Center>
    );
  }

  return (
    <Stack gap="md">
      <Group align="flex-end" gap="sm">
        <Select
          label={t("ops:subtitles.manage.library")}
          data={libraries.map((library) => ({ value: String(library.id), label: library.name }))}
          value={activeLibraryId}
          onChange={(value) => {
            setLibraryId(value);
            setPage(1);
          }}
          w={220}
          placeholder={t("ops:subtitles.manage.libraryPlaceholder")}
        />
        <Select
          label={t("ops:subtitles.manage.filter")}
          data={FILTERS.map((item) => ({
            value: item,
            label: t(`ops:subtitles.manage.filter_${item}`),
          }))}
          value={filter}
          onChange={(value) => {
            setFilter((value ?? "all") as Filter);
            setPage(1);
          }}
          w={160}
          allowDeselect={false}
        />
        <Text size="sm" c="dimmed" pb={6}>
          {t("ops:subtitles.manage.total", { total: inventoryQuery.data?.total ?? 0 })}
        </Text>
      </Group>

      {inventoryQuery.isError ? (
        <Alert
          color="red"
          icon={<IconAlertCircle size={16} />}
          title={t("ops:subtitles.manage.loadFailed")}
        >
          {extractErrorMessage(inventoryQuery.error, t("ops:subtitles.manage.loadFailed"))}
        </Alert>
      ) : null}

      <Table.ScrollContainer minWidth={720}>
        <Table striped highlightOnHover verticalSpacing="sm">
          <Table.Thead>
            <Table.Tr>
              <Table.Th>{t("ops:subtitles.manage.columns.video")}</Table.Th>
              <Table.Th w={110}>{t("ops:subtitles.manage.columns.number")}</Table.Th>
              <Table.Th>{t("ops:subtitles.manage.columns.subtitle")}</Table.Th>
              <Table.Th w={100}>{t("ops:subtitles.manage.columns.actions")}</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {(inventoryQuery.data?.items ?? []).map((item) => (
              <Table.Tr key={item.media_file_id}>
                <Table.Td>
                  <Tooltip label={item.path} withArrow openDelay={300}>
                    <Group gap={6} wrap="nowrap">
                      <IconFolder size={14} />
                      <Text size="sm" lineClamp={1}>
                        {item.path.split("/").pop() ?? item.path}
                      </Text>
                    </Group>
                  </Tooltip>
                </Table.Td>
                <Table.Td>
                  <Text size="sm" ff="monospace">
                    {item.number ?? EMPTY}
                  </Text>
                </Table.Td>
                <Table.Td>
                  {item.files.length === 0 ? (
                    <Text size="sm" c="dimmed">
                      {t("ops:subtitles.manage.noSubtitle")}
                    </Text>
                  ) : (
                    <Stack gap={2}>
                      {item.files.map((file) => (
                        <Group key={file.path} gap={6} wrap="nowrap">
                          <IconSubtitles size={14} />
                          <Text size="sm" lineClamp={1}>
                            {file.name}
                          </Text>
                          {file.language ? (
                            <Badge size="xs" variant="light" color="teal">
                              {file.language}
                            </Badge>
                          ) : null}
                          <Text size="xs" c="dimmed">
                            {formatFileSize(file.size)}
                          </Text>
                          <Text size="xs" c="dimmed">
                            {file.modified_at ? formatDateTime(file.modified_at, locale) : EMPTY}
                          </Text>
                        </Group>
                      ))}
                    </Stack>
                  )}
                </Table.Td>
                <Table.Td>
                  <Button
                    size="compact-sm"
                    variant="light"
                    leftSection={<IconSubtitles size={14} />}
                    onClick={() =>
                      setTarget({
                        id: item.media_file_id,
                        name: item.path.split("/").pop() ?? item.path,
                      })
                    }
                  >
                    {t("ops:subtitles.manage.manage")}
                  </Button>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Table.ScrollContainer>

      {inventoryQuery.data && inventoryQuery.data.items.length === 0 ? (
        <Center h={120}>
          <Text size="sm" c="dimmed">
            {t("ops:subtitles.manage.empty")}
          </Text>
        </Center>
      ) : null}

      {pages > 1 ? (
        <Group justify="center">
          <Pagination value={page} onChange={setPage} total={pages} size="sm" />
        </Group>
      ) : null}

      <Text size="xs" c="dimmed">
        <Anchor href="/subtitles" size="xs">
          {t("ops:subtitles.manage.gapHint")}
        </Anchor>
      </Text>

      <SubtitleFilesDialog
        mediaFileId={target?.id ?? null}
        videoName={target?.name}
        onClose={() => setTarget(null)}
        onChanged={() => {
          void inventoryQuery.refetch();
        }}
      />
    </Stack>
  );
}
