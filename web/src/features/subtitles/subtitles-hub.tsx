import { Tabs } from "@mantine/core";
import { useTranslation } from "react-i18next";
import { SubtitleManageView } from "@/features/subtitles/manage-view";
import { SubtitlesView } from "@/features/subtitles/subtitles-view";

/**
 * 字幕页: 一个入口两个标签页.
 *
 * 「字幕补全」是站点/转写视角(还缺多少、从哪儿取),
 * 「字幕管理」是库视角(每个视频旁边有哪些字幕文件, 可上传/下载/删除).
 * 两者面向同一件事, 分成两个侧栏项会让人以为要各点一次, 所以合并成一个.
 */
export function SubtitlesHub() {
  const { t } = useTranslation("ops");
  return (
    <Tabs defaultValue="fetch" keepMounted={false}>
      <Tabs.List>
        <Tabs.Tab value="fetch">{t("subtitles.tabs.fetch")}</Tabs.Tab>
        <Tabs.Tab value="manage">{t("subtitles.tabs.manage")}</Tabs.Tab>
      </Tabs.List>
      <Tabs.Panel value="fetch" pt="md">
        <SubtitlesView />
      </Tabs.Panel>
      <Tabs.Panel value="manage" pt="md">
        <SubtitleManageView />
      </Tabs.Panel>
    </Tabs>
  );
}
