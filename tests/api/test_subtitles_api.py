"""/subtitles 与字幕任务的接口约束."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.helpers import LOAD_TOLERANT_TIMEOUT

if TYPE_CHECKING:
    from httpx2 import AsyncClient

    from amane.db.models import MediaFile
    from amane.db.repository import Repository


class TestSubtitleTask:
    @pytest.mark.asyncio(loop_scope="function")
    async def test_invalid_payload_is_422(self, client: AsyncClient, stop_worker: None):
        bad_media = await client.post("tasks", json={"type": "subtitle_fetch", "media_file_id": "abc"})
        assert bad_media.status_code == 422
        bad_library = await client.post("tasks", json={"type": "subtitle_fetch", "library_id": "abc"})
        assert bad_library.status_code == 422

    @pytest.mark.asyncio(loop_scope="function")
    async def test_valid_payloads_are_accepted(self, client: AsyncClient, stop_worker: None):
        """两个字段都可空; 都空表示全库按缺口挑, 因此空 payload 也必须被接受."""
        empty = await client.post("tasks", json={"type": "subtitle_fetch"})
        assert empty.status_code == 202
        by_library = await client.post("tasks", json={"type": "subtitle_fetch", "library_id": 1})
        assert by_library.status_code == 202
        assert by_library.json()["payload"] == {"media_file_id": None, "library_id": 1, "number": None, "limit": 50}

        with_limit = await client.post("tasks", json={"type": "subtitle_fetch", "library_id": 1, "limit": 200})
        assert with_limit.status_code == 202
        assert with_limit.json()["payload"] == {"media_file_id": None, "library_id": 1, "number": None, "limit": 200}


class TestGenerationProbe:
    """转写端点的探测接口: 只报告能不能用, 不改配置也不入任务表."""

    @pytest.mark.asyncio(loop_scope="function")
    async def test_reports_disabled_when_generation_is_off(self, client: AsyncClient):
        response = await client.post("subtitles/generation/test")

        assert response.status_code == 200
        body = response.json()
        assert body["ok"] is False
        assert "未启用" in body["detail"]

    @pytest.mark.asyncio(loop_scope="function")
    async def test_reports_missing_endpoint(self, client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
        await client.patch("config", json={"subtitles": {"generation": {"enabled": True, "base_url": ""}}})

        response = await client.post("subtitles/generation/test")

        assert response.status_code == 200
        body = response.json()
        assert body["ok"] is False
        assert "没有配置转写端点" in body["detail"]

    @pytest.mark.asyncio(loop_scope="function")
    async def test_silent_probe_counts_as_reachable(self, client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
        """静音没有分段: 端点答了 200 就算通, 不能报成不可用."""
        from amane.api.routes import subtitles as routes
        from amane.subtitles.whisper import WhisperError

        async def fake_transcribe(*args, **kwargs):
            raise WhisperError("转写端点没有返回分段 (response_format 需要 verbose_json)")

        monkeypatch.setattr(routes, "transcribe", fake_transcribe)
        await client.patch(
            "config",
            json={"subtitles": {"generation": {"enabled": True, "base_url": "http://whisper.local/v1"}}},
        )

        response = await client.post("subtitles/generation/test")

        body = response.json()
        assert body["ok"] is True
        assert "静音探测" in body["detail"]
        assert body["latency_ms"] >= 0


class TestUpload:
    """手动上传字幕: 落在视频旁边, 并点亮外挂字幕角标."""

    async def _seed(self, repo: Repository, root: Path) -> MediaFile:
        root.mkdir(parents=True, exist_ok=True)
        library = await repo.create_library(
            name="上传库",
            path=str(root),
            subtitle_extensions=[".srt", ".ass"],
            write_nfo=False,
        )
        video = root / "AD-1.mp4"
        video.write_bytes(b"x")
        media = await repo.create_media_file(library_id=library.id, path=str(video), number="AD-1")
        assert media is not None
        return media

    @pytest.mark.asyncio(loop_scope="function")
    async def test_upload_lands_next_to_the_video(self, client: AsyncClient, repo: Repository, tmp_path: Path):
        media = await self._seed(repo, tmp_path / "lib")

        response = await client.post(
            "subtitles/upload",
            data={"media_file_id": str(media.id), "language": "zh"},
            files={"file": ("AD-1.srt", b"1\n00:00:00,000 --> 00:00:01,000\n\xe4\xbd\xa0\xe5\xa5\xbd\n", "text/plain")},
        )

        assert response.status_code == 200
        body = response.json()
        target = Path(body["path"])
        assert target.name == "AD-1.zh.srt"
        assert target.is_file()
        assert body["bytes_written"] > 0
        refreshed = await repo.get_media_file(media.id)
        assert refreshed is not None and refreshed.has_external_subtitle is True

    @pytest.mark.asyncio(loop_scope="function")
    async def test_unknown_suffix_is_422(self, client: AsyncClient, repo: Repository, tmp_path: Path):
        media = await self._seed(repo, tmp_path / "lib")

        response = await client.post(
            "subtitles/upload",
            data={"media_file_id": str(media.id)},
            files={"file": ("AD-1.txt", b"hello", "text/plain")},
        )

        assert response.status_code == 422
        assert "字幕格式不支持" in response.json()["detail"]

    @pytest.mark.asyncio(loop_scope="function")
    async def test_unknown_media_is_404(self, client: AsyncClient, repo: Repository, tmp_path: Path):
        await self._seed(repo, tmp_path / "lib")

        response = await client.post(
            "subtitles/upload",
            data={"media_file_id": "999999"},
            files={"file": ("AD-1.srt", b"1\n", "text/plain")},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio(loop_scope="function")
    @pytest.mark.parametrize("language", ["a/b", "..", "zh-cn-extra-long", "zh CN"])
    async def test_bad_language_is_422(self, client: AsyncClient, repo: Repository, tmp_path: Path, language: str):
        """语言标记会拼进文件名, 放开等于允许任意路径段."""
        media = await self._seed(repo, tmp_path / "lib")

        response = await client.post(
            "subtitles/upload",
            data={"media_file_id": str(media.id), "language": language},
            files={"file": ("AD-1.srt", b"1\n", "text/plain")},
        )

        assert response.status_code == 422
        assert "语言标记不合法" in response.json()["detail"]

    @pytest.mark.asyncio(loop_scope="function")
    async def test_pointer_file_accepts_upload(self, client: AsyncClient, repo: Repository, tmp_path: Path):
        """.strm 没有音轨, 手动上传是唯一能补字幕的路子: 字幕落在指针文件旁边."""
        library = await repo.create_library(
            name="strm库",
            path=str(tmp_path / "strm"),
            subtitle_extensions=[".srt"],
            write_nfo=False,
        )
        (tmp_path / "strm").mkdir()
        pointer = tmp_path / "strm" / "AD-2.strm"
        pointer.write_text("http://example.com/a.mp4")
        media = await repo.create_media_file(library_id=library.id, path=str(pointer), number="AD-2")
        assert media is not None

        response = await client.post(
            "subtitles/upload",
            data={"media_file_id": str(media.id)},
            files={"file": ("AD-2.srt", b"1\n", "text/plain")},
        )

        assert response.status_code == 200
        assert Path(response.json()["path"]).name == "AD-2.zh.srt"


class TestSubtitleFiles:
    """列出 / 删除视频旁边的字幕: 替换错版字幕用."""

    async def _seed(self, repo: Repository, root: Path) -> MediaFile:
        root.mkdir(parents=True, exist_ok=True)
        library = await repo.create_library(
            name="字幕库", path=str(root), subtitle_extensions=[".srt", ".ass"], write_nfo=False
        )
        video = root / "AD-1.mp4"
        video.write_bytes(b"x")
        media = await repo.create_media_file(library_id=library.id, path=str(video), number="AD-1")
        (root / "AD-1.zh.srt").write_text("1\n")
        (root / "AD-1.机翻.srt").write_text("2\n")
        (root / "poster.jpg").write_bytes(b"jpg")
        return media

    @pytest.mark.asyncio(loop_scope="function")
    async def test_lists_only_subtitles(self, client: AsyncClient, repo: Repository, tmp_path: Path):
        media = await self._seed(repo, tmp_path / "lib")

        response = await client.get("subtitles/files", params={"media_file_id": media.id})

        assert response.status_code == 200
        body = response.json()
        names = sorted(item["name"] for item in body["files"])
        assert names == ["AD-1.zh.srt", "AD-1.机翻.srt"]
        assert body["extensions"] == [".ass", ".srt"]
        languages = {item["name"]: item["language"] for item in body["files"]}
        assert languages["AD-1.zh.srt"] == "zh"

    @pytest.mark.asyncio(loop_scope="function")
    async def test_delete_removes_the_file_and_clears_the_badge(
        self, client: AsyncClient, repo: Repository, tmp_path: Path
    ):
        media = await self._seed(repo, tmp_path / "lib")
        await repo.update_media_file(media.id, has_external_subtitle=True)

        response = await client.post(
            "subtitles/delete",
            data={"media_file_id": str(media.id), "path": str(tmp_path / "lib" / "AD-1.zh.srt")},
        )

        assert response.status_code == 200
        remaining = [item["name"] for item in response.json()["files"]]
        assert remaining == ["AD-1.机翻.srt"]
        refreshed = await repo.get_media_file(media.id)
        assert refreshed is not None and refreshed.has_external_subtitle is True

        last = await client.post(
            "subtitles/delete",
            data={"media_file_id": str(media.id), "path": str(tmp_path / "lib" / "AD-1.机翻.srt")},
        )
        assert last.status_code == 200
        assert last.json()["files"] == []
        refreshed = await repo.get_media_file(media.id)
        assert refreshed is not None and refreshed.has_external_subtitle is False

    @pytest.mark.asyncio(loop_scope="function")
    async def test_download_returns_the_file_bytes(self, client: AsyncClient, repo: Repository, tmp_path: Path):
        media = await self._seed(repo, tmp_path / "lib")
        target = tmp_path / "lib" / "AD-1.zh.srt"

        response = await client.get("subtitles/download", params={"media_file_id": media.id, "path": str(target)})

        assert response.status_code == 200
        assert response.text == "1\n"
        assert response.headers["content-type"].startswith("text/plain")
        # 中文名要走 RFC 5987 编码, 否则部分浏览器保存成乱码
        assert "filename" in response.headers["content-disposition"]

    @pytest.mark.asyncio(loop_scope="function")
    async def test_download_refuses_paths_outside_the_video_dir(
        self, client: AsyncClient, repo: Repository, tmp_path: Path
    ):
        media = await self._seed(repo, tmp_path / "lib")
        stray = tmp_path / "elsewhere.srt"
        stray.write_text("1\n")

        response = await client.get("subtitles/download", params={"media_file_id": media.id, "path": str(stray)})

        assert response.status_code == 422
        assert "同目录" in response.json()["detail"]

    @pytest.mark.asyncio(loop_scope="function")
    async def test_download_refuses_following_a_symlink_out_of_the_dir(
        self, client: AsyncClient, repo: Repository, tmp_path: Path
    ):
        """父目录比对能过 (软链就在库里), 但解析后指向库外 —— 读出来就是越界."""
        media = await self._seed(repo, tmp_path / "lib")
        secret = tmp_path / "outside"
        secret.mkdir()
        target = secret / "real.srt"
        target.write_text("keep me\n")
        link = tmp_path / "lib" / "AD-1.en.srt"
        link.symlink_to(target)

        response = await client.get("subtitles/download", params={"media_file_id": media.id, "path": str(link)})

        assert response.status_code == 422
        assert "真实位置" in response.json()["detail"]

    @pytest.mark.asyncio(loop_scope="function")
    async def test_download_refuses_non_subtitle_suffix(self, client: AsyncClient, repo: Repository, tmp_path: Path):
        media = await self._seed(repo, tmp_path / "lib")
        poster = tmp_path / "lib" / "poster.jpg"

        response = await client.get("subtitles/download", params={"media_file_id": media.id, "path": str(poster)})

        assert response.status_code == 422
        assert "不是字幕文件" in response.json()["detail"]

    @pytest.mark.asyncio(loop_scope="function")
    async def test_download_missing_file_is_404(self, client: AsyncClient, repo: Repository, tmp_path: Path):
        media = await self._seed(repo, tmp_path / "lib")

        response = await client.get(
            "subtitles/download",
            params={"media_file_id": media.id, "path": str(tmp_path / "lib" / "AD-1.gone.srt")},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio(loop_scope="function")
    async def test_delete_refuses_paths_outside_the_video_dir(
        self, client: AsyncClient, repo: Repository, tmp_path: Path
    ):
        media = await self._seed(repo, tmp_path / "lib")
        stray = tmp_path / "elsewhere.srt"
        stray.write_text("1\n")

        response = await client.post(
            "subtitles/delete",
            data={"media_file_id": str(media.id), "path": str(stray)},
        )

        assert response.status_code == 422
        assert "同目录" in response.json()["detail"]
        assert stray.is_file()

    @pytest.mark.asyncio(loop_scope="function")
    async def test_upload_accepts_a_custom_name(self, client: AsyncClient, repo: Repository, tmp_path: Path):
        media = await self._seed(repo, tmp_path / "lib")

        response = await client.post(
            "subtitles/upload",
            data={"media_file_id": str(media.id), "filename": "AD-1.人工校对.srt"},
            files={"file": ("x.srt", b"1\n", "text/plain")},
        )

        assert response.status_code == 200
        assert Path(response.json()["path"]).name == "AD-1.人工校对.srt"

    @pytest.mark.asyncio(loop_scope="function")
    async def test_upload_refuses_bad_custom_names(self, client: AsyncClient, repo: Repository, tmp_path: Path):
        media = await self._seed(repo, tmp_path / "lib")

        separator = await client.post(
            "subtitles/upload",
            data={"media_file_id": str(media.id), "filename": "../evil.srt"},
            files={"file": ("x.srt", b"1\n", "text/plain")},
        )
        mismatch = await client.post(
            "subtitles/upload",
            data={"media_file_id": str(media.id), "filename": "AD-1.srt"},
            files={"file": ("x.ass", b"1\n", "text/plain")},
        )

        assert separator.status_code == 422
        assert mismatch.status_code == 422


class _GatedLock:
    """把进入时刻与放行分开的锁替身.

    路由拿到库锁后会先做完锁外那半段工作再进锁; 让 ``__aenter__`` 先报信再等待, 测试就能确定
    "锁外读已经发生", 接着改库里的路径, 从而分辨目标是按旧路径还是按锁内重读的路径算出来的.
    """

    def __init__(self) -> None:
        self.entered = asyncio.Event()
        self.resumed = asyncio.Event()

    async def __aenter__(self) -> _GatedLock:
        self.entered.set()
        await self.resumed.wait()
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        return None


class _GatedLocks:
    """替掉 ``runtime.library_locks``: 无论按哪个库号取锁, 都返回同一把闸门锁."""

    def __init__(self) -> None:
        self.lock = _GatedLock()

    async def get(self, library_id: int | None) -> _GatedLock:
        return self.lock


class TestSubtitleInventory:
    """按库盘点的接口: 「字幕管理」页用它一屏看到每个视频旁的字母文件."""

    async def _seed(self, repo: Repository, root: Path) -> tuple[int, int]:
        """两个库各一个视频: 前者有字幕, 后者没有."""
        root.mkdir(parents=True, exist_ok=True)
        with_sub = await repo.create_library(
            name="有字幕库", path=str(root / "a"), subtitle_extensions=[".srt"], write_nfo=False
        )
        without_sub = await repo.create_library(
            name="缺字幕库", path=str(root / "b"), subtitle_extensions=[".srt"], write_nfo=False
        )
        assert with_sub.id is not None and without_sub.id is not None
        for library_id, name, subtitle in (
            (with_sub.id, "A-1.mp4", "A-1.zh.srt"),
            (without_sub.id, "B-2.mp4", None),
        ):
            folder = root / ("a" if library_id == with_sub.id else "b")
            folder.mkdir(parents=True, exist_ok=True)
            video = folder / name
            video.write_bytes(b"x")
            await repo.create_media_file(library_id=library_id, path=str(video), number=name.split(".")[0])
            if subtitle is not None:
                (folder / subtitle).write_text("1\n")
        return with_sub.id, without_sub.id

    @pytest.mark.asyncio(loop_scope="function")
    async def test_lists_videos_with_their_subtitles(self, client: AsyncClient, repo: Repository, tmp_path: Path):
        library_id, _ = await self._seed(repo, tmp_path / "inv")

        response = await client.get("subtitles/inventory", params={"library_id": library_id})

        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 1
        item = body["items"][0]
        assert item["number"] == "A-1"
        assert item["extensions"] == [".srt"]
        assert [entry["name"] for entry in item["files"]] == ["A-1.zh.srt"]

    @pytest.mark.asyncio(loop_scope="function")
    async def test_filter_without_returns_the_video_missing_subtitles(
        self, client: AsyncClient, repo: Repository, tmp_path: Path
    ):
        _, without_id = await self._seed(repo, tmp_path / "inv")

        response = await client.get("subtitles/inventory", params={"library_id": without_id, "filter": "without"})

        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 1
        assert body["items"][0]["files"] == []
        # filter=with 时同一库应该查不到东西
        empty = await client.get("subtitles/inventory", params={"library_id": without_id, "filter": "with"})
        assert empty.json()["items"] == []

    @pytest.mark.asyncio(loop_scope="function")
    async def test_unknown_library_is_404(self, client: AsyncClient):
        response = await client.get("subtitles/inventory", params={"library_id": 999})

        assert response.status_code == 404
        assert response.json()["detail"] == "媒体库不存在"

    @pytest.mark.asyncio(loop_scope="function")
    async def test_page_size_is_capped(self, client: AsyncClient, repo: Repository, tmp_path: Path):
        library_id, _ = await self._seed(repo, tmp_path / "inv")

        response = await client.get("subtitles/inventory", params={"library_id": library_id, "limit": 51})

        assert response.status_code == 422


class TestLockedReread:
    """等锁期间视频被搬走: 目标名必须按锁内重读到的路径算."""

    async def _seed(self, repo: Repository, root: Path) -> MediaFile:
        root.mkdir(parents=True, exist_ok=True)
        library = await repo.create_library(
            name="搬运库", path=str(root), subtitle_extensions=[".srt"], write_nfo=False
        )
        video = root / "AD-1.mp4"
        video.write_bytes(b"x")
        media = await repo.create_media_file(library_id=library.id, path=str(video), number="AD-1")
        assert media is not None
        return media

    @pytest.mark.asyncio(loop_scope="function")
    async def test_upload_follows_a_video_moved_while_waiting(
        self, app, client: AsyncClient, repo: Repository, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        media = await self._seed(repo, tmp_path / "lib")
        gated = _GatedLocks()
        monkeypatch.setattr(app.state.runtime, "library_locks", gated)
        destination = tmp_path / "lib" / "已整理"

        request = asyncio.create_task(
            client.post(
                "subtitles/upload",
                data={"media_file_id": str(media.id), "language": "zh"},
                files={"file": ("AD-1.srt", b"1\n", "text/plain")},
            )
        )
        await asyncio.wait_for(gated.lock.entered.wait(), timeout=LOAD_TOLERANT_TIMEOUT)

        # 整理任务在这段时间里搬走了视频并改写了库里的路径.
        destination.mkdir()
        (tmp_path / "lib" / "AD-1.mp4").rename(destination / "AD-1.mp4")
        await repo.update_media_file(media.id, path=str(destination / "AD-1.mp4"))
        gated.lock.resumed.set()

        response = await request
        assert response.status_code == 200, response.text
        assert Path(response.json()["path"]) == destination / "AD-1.zh.srt"
        assert (destination / "AD-1.zh.srt").is_file()
        assert not (tmp_path / "lib" / "AD-1.zh.srt").exists()

    @pytest.mark.asyncio(loop_scope="function")
    async def test_delete_refuses_the_stale_directory(
        self, app, client: AsyncClient, repo: Repository, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """视频搬走后, 客户端给的旧目录不再与被重读的视频路径同目录, 因此拒绝删除."""
        media = await self._seed(repo, tmp_path / "lib")
        subtitle = tmp_path / "lib" / "AD-1.zh.srt"
        subtitle.write_text("1\n")
        gated = _GatedLocks()
        monkeypatch.setattr(app.state.runtime, "library_locks", gated)
        destination = tmp_path / "lib" / "已整理"

        request = asyncio.create_task(
            client.post(
                "subtitles/delete",
                data={"media_file_id": str(media.id), "path": str(subtitle)},
            )
        )
        await asyncio.wait_for(gated.lock.entered.wait(), timeout=LOAD_TOLERANT_TIMEOUT)

        destination.mkdir()
        (tmp_path / "lib" / "AD-1.mp4").rename(destination / "AD-1.mp4")
        subtitle.rename(destination / "AD-1.zh.srt")
        await repo.update_media_file(media.id, path=str(destination / "AD-1.mp4"))
        gated.lock.resumed.set()

        response = await request
        assert response.status_code == 422
        assert "同目录" in response.json()["detail"]
        assert (destination / "AD-1.zh.srt").is_file()
