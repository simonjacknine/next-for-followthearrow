"""Exercise the Follow The Arrow reader with the real Guide helpers in Lua 5.1."""
from pathlib import Path

import pytest
from lupa.lua51 import LuaRuntime


ROOT = Path(__file__).resolve().parents[1]
FIRST = "/cleartarget\n/targetexact Guide NPC\n/cleartarget [dead]"
NEXT = "\n/targetexact [noexists] Other NPC\n/cleartarget [dead]"


@pytest.fixture
def lua():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.execute("""
        NS = {}
        setmetatable(_G, {__index=function(_, key) error("early lookup: " .. key) end})
    """)
    for path in ("Guide.lua", "Adapter.lua"):
        runtime.execute((ROOT / path).read_text(encoding="utf-8"), "NextFollowTheArrow", runtime.globals().NS)
    runtime.execute("""
        setmetatable(_G, nil)
        secret = {}
        function issecretvalue(v) return rawequal(v, secret) end
        interface, loaded = 16001, true
        function GetBuildInfo() return "1.60.1", "", "", interface end
        C_AddOns = {IsAddOnLoaded=function(name)
            local active = name == "FollowTheArrow" and loaded
            return active, active
        end}
        FTACharDB = {progress={activeModuleId="test_guide"}}
        FTADB = {profile={general={}}}
        index, lookups, reads = 25, 0, 0
        function GetMacroIndexByName(name)
            lookups = lookups + 1
            assert(name == "FTA Target")
            return index
        end
        function GetMacroBody(i)
            reads = reads + 1
            assert(i == 25)
            return body
        end
        function invalid()
            local ok, rows = pcall(NS.Read, {})
            return not ok or rows == nil
        end
    """)
    runtime.globals().body = FIRST
    return runtime


def test_probe_is_lazy_and_supports_the_legacy_loader(lua):
    lua.execute("""
        loaded = false
        assert(NS.Available() == false)
        loaded = true
        assert(NS.Available() == true)
        C_AddOns = nil
        function IsAddOnLoaded(name) return name == "FollowTheArrow" end
        assert(NS.Available() == true and lookups == 0 and reads == 0)
        assert(NS.Read({})[1].targetName == "Guide NPC")
    """)


@pytest.mark.parametrize("change", [
    "interface = 120105", "WOW_PROJECT_ID, WOW_PROJECT_MAINLINE = 1, 1",
    "loaded = false", "loaded = 1", "secret = true", "secret = interface",
    "C_AddOns = nil", "C_AddOns.IsAddOnLoaded = error", "GetBuildInfo = error",
    "secret = GetBuildInfo", "secret = C_AddOns", "secret = C_AddOns.IsAddOnLoaded",
    "C_AddOns.IsAddOnLoaded = function() return true, false end",
    "C_AddOns.IsAddOnLoaded = function() return true, secret end",
    "GetMacroIndexByName = nil", "GetMacroBody = false", "secret = GetMacroBody",
])
def test_unavailable_host_cannot_reuse_a_macro(lua, change):
    lua.execute(change)
    lua.execute("assert(NS.Available() == false and invalid() and lookups == 0 and reads == 0)")


@pytest.mark.parametrize("separator", ["\n", "\r\n"])
def test_only_clean_names_cross_the_boundary_in_published_order(lua, separator):
    body = (FIRST.replace("Guide NPC", " |cff00ff00Käpt'n Änne|r ") + NEXT
            + "\n/ping [@target]\n/targetmarker [@target] 8\n/cast Unrelated Spell" + NEXT)
    lua.globals().body = body.replace("\n", separator)
    rows = lua.eval("NS.Read({})")
    assert set(rows) == {1, 2}
    assert dict(rows[1]) == dict(targetName="Käpt'n Änne", scope="guide", entityKind="npc",
                                 intent="interact", priorityHint="primary")
    assert dict(rows[2]) == dict(targetName="Other NPC", scope="guide", entityKind="npc",
                                 intent="interact")


def test_reads_fresh_data_when_the_host_rotates_or_clears_the_targets(lua):
    lua.execute("""
        FTADB = nil
        local first, second = NS.Read({}), NS.Read({})
        assert(first ~= second and first[1] ~= second[1])
        body = body:gsub("Guide NPC", "New NPC")
        local rotated = NS.Read({})
        assert(rotated[1].targetName == "New NPC" and rotated[1].priorityHint == "primary")
        assert(first[1].targetName == "Guide NPC")
        body = ""
        local empty = NS.Read({})
        assert(next(empty) == nil and empty ~= NS.Read({}))
    """)


@pytest.mark.parametrize("change", [
    "FTACharDB = nil", "FTACharDB.progress = nil", "FTACharDB.progress.activeModuleId = nil",
    "FTACharDB.progress.activeModuleId = ''", "FTADB.profile.general.enableTargetingMacro = false",
])
def test_no_active_guide_or_disabled_targeting_skips_even_the_lookup(lua, change):
    lua.execute(change)
    lua.execute("assert(next(NS.Read({})) == nil and lookups == 0)")


def test_missing_macro_is_empty_and_never_uses_slot_zero(lua):
    lua.execute("index = 0; assert(next(NS.Read({})) == nil and reads == 0)")


@pytest.mark.parametrize("change", [
    "secret = FTACharDB", "secret = FTACharDB.progress", "secret = 'test_guide'",
    "secret = FTADB", "secret = FTADB.profile", "secret = FTADB.profile.general",
    "FTADB.profile.general.enableTargetingMacro = secret", "FTACharDB.progress = 1",
    "FTACharDB.progress.activeModuleId = 42", "FTADB.profile.general = 'bad'",
    "GetMacroIndexByName = error", "secret = index", "index = -1", "index = 1.5",
])
def test_invalid_state_or_index_never_reads_the_body(lua, change):
    lua.execute(change)
    lua.execute("assert(invalid() and reads == 0)")


@pytest.mark.parametrize("change", [
    "GetMacroBody = error", "secret = body", "body = nil", "body = {}",
    "body = body .. string.rep('x', 256 - #body)",
])
def test_unreadable_or_oversized_body_invalidates_the_result(lua, change):
    lua.execute(change)
    lua.execute("assert(invalid())")


@pytest.mark.parametrize("body", [
    "/use Something", "/ping [@target]\n" + FIRST, FIRST.removeprefix("/cleartarget\n"),
    "/run ignored\r" + FIRST, "\n" + FIRST,
])
def test_never_searches_inside_unsigned_guide_commands(lua, body):
    lua.globals().body = body
    lua.execute("assert(next(NS.Read({})) == nil)")


@pytest.mark.parametrize("body", [
    "/cleartarget", "/cleartarget\n/targetexact Incomplete", FIRST.replace("[dead]", "[help]"),
    FIRST.replace("/targetexact", "/target"), FIRST.replace("Guide NPC", "[noexists] Bad"),
    FIRST.replace("Guide NPC", "Bad;name"), FIRST.replace("Guide NPC", "Bad/run"),
    FIRST.replace("Guide NPC", "Bad|name"), FIRST.replace("Guide NPC", "A" * 181),
    FIRST.replace("Guide NPC", "junk\r/targetexact Bad"), FIRST.replace("NPC\n", "NPC\r\r\n"),
])
def test_requires_a_complete_safe_first_pair(lua, body):
    lua.globals().body = body
    lua.execute("assert(invalid())")


@pytest.mark.parametrize("tail", [
    NEXT.replace("[noexists] ", ""), NEXT.replace("[dead]", "[harm]"),
    NEXT.replace("Other NPC", "Bad;name"), "\n\n", "\n/run ignored\n",
])
def test_stops_at_the_first_interruption_even_if_valid_pairs_follow(lua, tail):
    lua.globals().body = FIRST + tail + NEXT
    lua.execute("local rows = NS.Read({}); assert(#rows == 1 and rows[1].targetName == 'Guide NPC')")


def test_five_slots_and_a_body_of_exactly_255_bytes(lua):
    body = FIRST.replace("Guide NPC", "A") + "".join(NEXT.replace("Other NPC", c) for c in "BCDE")
    lua.globals().body = (body + "\n/stopmacro").ljust(255)
    rows = lua.eval("NS.Read({})")
    assert [rows[i].targetName for i in range(1, len(rows) + 1)] == list("ABCDE")
