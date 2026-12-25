"""Tests for per-project bank derivation."""

import subprocess

import pytest

from hindsight_devin_desktop.project import (
    bank_override,
    derive_project_slug,
    project_bank_id,
    slug_from_remote,
    write_bank_override,
)


class TestSlugFromRemote:
    @pytest.mark.parametrize(
        "url,expected",
        [
            ("git@github.com:acme/web.git", "acme-web"),
            ("https://github.com/acme/web.git", "acme-web"),
            ("https://github.com/acme/web", "acme-web"),
            ("ssh://git@github.com/acme/web.git", "acme-web"),
            ("git@gitlab.com:group/sub/proj.git", "group-sub-proj"),
            ("https://user:token@github.com/Acme/My_Repo.git", "acme-my-repo"),
        ],
    )
    def test_owner_repo_slug(self, url, expected):
        assert slug_from_remote(url) == expected

    def test_same_slug_across_protocols(self):
        # Teammates cloning over different protocols get the same project bank.
        assert slug_from_remote("git@github.com:acme/web.git") == slug_from_remote("https://github.com/acme/web.git")


def _git(args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


class TestDerive:
    def test_prefers_git_remote(self, tmp_path):
        _git(["init", "-q"], tmp_path)
        _git(["remote", "add", "origin", "git@github.com:acme/web.git"], tmp_path)
        slug, source = derive_project_slug(tmp_path)
        assert slug == "acme-web"
        assert "remote" in source

    def test_falls_back_to_repo_folder(self, tmp_path):
        repo = tmp_path / "MyCoolRepo"
        repo.mkdir()
        _git(["init", "-q"], repo)  # no remote
        slug, source = derive_project_slug(repo)
        assert slug == "mycoolrepo"
        assert "folder" in source

    def test_falls_back_to_folder_without_git(self, tmp_path):
        plain = tmp_path / "Plain Dir"
        plain.mkdir()
        slug, source = derive_project_slug(plain)
        assert slug == "plain-dir"

    def test_project_bank_id_prefixes_global(self, tmp_path):
        _git(["init", "-q"], tmp_path)
        _git(["remote", "add", "origin", "git@github.com:acme/web.git"], tmp_path)
        bank, _ = project_bank_id("devin-desktop", tmp_path)
        assert bank == "devin-desktop-acme-web"


class TestBankOverride:
    def test_none_when_unset(self, tmp_path, monkeypatch):
        monkeypatch.delenv("HINDSIGHT_DEVIN_DESKTOP_BANK_ID", raising=False)
        assert bank_override(tmp_path) is None

    def test_env_wins_over_file(self, tmp_path, monkeypatch):
        write_bank_override(tmp_path, "file-bank")
        monkeypatch.setenv("HINDSIGHT_DEVIN_DESKTOP_BANK_ID", "env-bank")
        assert bank_override(tmp_path) == "env-bank"

    def test_file_read_when_no_env(self, tmp_path, monkeypatch):
        monkeypatch.delenv("HINDSIGHT_DEVIN_DESKTOP_BANK_ID", raising=False)
        write_bank_override(tmp_path, "file-bank")
        assert bank_override(tmp_path) == "file-bank"

    def test_empty_env_treated_as_unset(self, tmp_path, monkeypatch):
        write_bank_override(tmp_path, "file-bank")
        monkeypatch.setenv("HINDSIGHT_DEVIN_DESKTOP_BANK_ID", "  ")
        assert bank_override(tmp_path) == "file-bank"


class TestWriteBankOverride:
    def test_writes_file(self, tmp_path):
        assert write_bank_override(tmp_path, "custom") == "written"
        assert (tmp_path / ".devin" / "hindsight-bank").read_text().strip() == "custom"

    def test_unchanged_when_matching(self, tmp_path):
        write_bank_override(tmp_path, "custom")
        assert write_bank_override(tmp_path, "custom") == "unchanged"

    def test_remove_clears_file(self, tmp_path):
        write_bank_override(tmp_path, "custom")
        assert write_bank_override(tmp_path, None) == "removed"
        assert not (tmp_path / ".devin" / "hindsight-bank").exists()

    def test_remove_missing_is_unchanged(self, tmp_path):
        assert write_bank_override(tmp_path, None) == "unchanged"
