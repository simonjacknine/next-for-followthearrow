local _, NS = ...

local function probe()
    local project, mainline = WOW_PROJECT_ID, WOW_PROJECT_MAINLINE
    if not NS.Readable(project) or not NS.Readable(mainline) then return false end
    if project and mainline then
        if project == mainline then return false end
    else
        if not NS.Readable(GetBuildInfo) or type(GetBuildInfo) ~= "function" then return false end
        local interface = select(4, GetBuildInfo())
        if not NS.Integer(interface) or (interface >= 120000 and interface < 130000) then return false end
    end
    if not NS.Readable(C_AddOns) then return false end
    local check = C_AddOns and C_AddOns.IsAddOnLoaded
    if not NS.Readable(check) then return false end
    check = check or IsAddOnLoaded
    if not NS.Readable(check) or type(check) ~= "function" then return false end
    local loading, loaded = check("FollowTheArrow")
    return NS.Readable(loading) and NS.Readable(loaded)
        and (loaded == true or (loaded == nil and loading == true))
        and NS.Readable(GetMacroIndexByName) and type(GetMacroIndexByName) == "function"
        and NS.Readable(GetMacroBody) and type(GetMacroBody) == "function"
end

function NS.Available()
    local ok, available = pcall(probe)
    return ok and available == true
end

-- Missing settings use FTA's defaults. Unreadable state must never enable a stale macro.
local empty = {}
local function record(value)
    if not NS.Readable(value) then return end
    if value == nil then return empty end
    if type(value) == "table" then return value end
end

local function targets(body)
    if not NS.Readable(body) or type(body) ~= "string" or #body > 255 then return nil end
    -- Keep empty lines and never skip ahead to a later command or target block.
    local lines = (body:gsub("\r\n", "\n") .. "\n"):gmatch("([^\n]*)\n")
    local rows = {}
    if lines() ~= "/cleartarget" then return rows end
    for slot = 1, 5 do
        local line = lines()
        if not line then break end
        local pattern = slot == 1 and "^/targetexact ([^\r]+)$" or "^/targetexact %[noexists%] ([^\r]+)$"
        local name = NS.SafeName(line:match(pattern))
        if not name or lines() ~= "/cleartarget [dead]" then break end
        rows[slot] = {targetName=name, scope="guide", entityKind="npc", intent="interact",
            priorityHint=slot == 1 and "primary" or nil}
    end
    if #rows > 0 then return rows end
    return nil
end

function NS.Read(context)
    if not NS.Available() then return nil end
    local character = record(FTACharDB)
    local progress = character and record(character.progress)
    if not progress then return nil end
    local module = progress.activeModuleId
    if not NS.Readable(module) then return nil end
    if module == nil or module == "" then return {} end
    if type(module) ~= "string" then return nil end

    local db = record(FTADB)
    local profile = db and record(db.profile)
    local general = profile and record(profile.general)
    if not general then return nil end
    local enabled = general.enableTargetingMacro
    if not NS.Readable(enabled) or (enabled ~= nil and type(enabled) ~= "boolean") then return nil end
    if enabled == false then return {} end

    local index = GetMacroIndexByName("FTA Target")
    if not NS.Integer(index, 0) then return nil end
    if index == 0 then return {} end
    return targets(GetMacroBody(index))
end
