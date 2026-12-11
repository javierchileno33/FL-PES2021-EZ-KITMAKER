//! Team list: Team.bin (+ livecpk override) joined with the Sider kit-server map and the game's own kit files.
use super::index::GameIndex;
use super::kitserver::{effective_map, parse_map, read_team_folder, read_text};
use anyhow::{anyhow, Result};
use regex::Regex;
use serde::Serialize;
use std::collections::{BTreeMap, HashMap, HashSet};

#[derive(Serialize, Clone, Debug)]
#[serde(rename_all = "camelCase")]
pub struct KitSlotInfo {
    pub slot: String,
    pub source: String, // "kitserver" | "game"
    #[serde(skip_serializing_if = "Option::is_none")]
    pub file: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub config: Option<BTreeMap<String, String>>,
}

#[derive(Serialize, Clone, Debug)]
#[serde(rename_all = "camelCase")]
pub struct TeamInfo {
    pub id: u32,
    pub name: String,
    pub abbr: String,
    pub league: String,
    pub country: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub tier: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub kit_folder: Option<String>,
    pub managed_by_us: bool,
    pub slots: Vec<KitSlotInfo>,
    pub has_emblem: bool,
}

pub use crate::game::competitions::REFEREE_BASE;

/// Referee kit sets are listed as teams, one per competition (see game/competitions.rs): `p1`..`p5` are referee_1..5.ftex, and
/// `p6`..`p9` the game's own variant textures (referee_EU_1..4, referee_ACL_1..4) where the competition has them.
/// `abbr` is the competition code, `league` the category of the list and `tier` the order inside it.
pub fn referee_teams(entries: &[crate::game::competitions::Entry]) -> Vec<TeamInfo> {
    entries.iter().map(|e| TeamInfo {
        id: e.id, name: e.name.clone(), abbr: e.code.clone(), league: e.group.clone(), country: "Árbitros".into(), tier: Some(e.order()),
        kit_folder: None, managed_by_us: false, has_emblem: false,
        slots: (1..=5).map(|k| KitSlotInfo { slot: format!("p{k}"), source: "referee".into(), file: None, config: None }).collect(),
    }).collect()
}

const REC: usize = 1532;
const NAME_OFF: usize = 368;
const ABBR_OFF: usize = 882;

fn cstr(b: &[u8]) -> String {
    let z = b.iter().position(|&c| c == 0).unwrap_or(b.len());
    String::from_utf8_lossy(&b[..z]).into_owned()
}

/// (id, name, abbreviation, country id of the Country.bin: `(u32 @64 >> 9) & 0x1ff`, checked on 21 countries)
pub fn parse_team_bin(d: &[u8]) -> Vec<(u32, String, String, u32)> {
    let mut out = vec![];
    let mut o = 0;
    while o + REC <= d.len() {
        let id = u32::from_le_bytes(d[o + 8..o + 12].try_into().unwrap());
        let name = cstr(&d[o + NAME_OFF..o + NAME_OFF + 70]);
        let abbr = cstr(&d[o + ABBR_OFF..o + ABBR_OFF + 4]);
        let cid = (u32::from_le_bytes(d[o + 64..o + 68].try_into().unwrap()) >> 9) & 0x1ff;
        if !name.is_empty() { out.push((id, name, abbr, cid)); }
        o += REC;
    }
    out
}

pub fn kit_tex_name(id: u32, slot: &str) -> String { format!("u{id:04}{slot}") }
pub const KIT_TEX_DIR: &str = "Asset/model/character/uniform/texture/#windx11/";
/// Variants of a crest file, best first: a few teams (Sporting CP) only have the `_w` ones in the game.
pub const EMBLEM_SUFFIXES: [&str; 9] = ["_ll", "_l", "", "_w_ll", "_w_l", "_w", "_b_ll", "_b_l", "_b"];
pub fn emblem_path(id: u32, suffix: &str) -> String { format!("common/render/symbol/flag/e_{id:06}_r{suffix}.png") }

fn country_key(k: &str) -> Option<&'static str> {
    Some(match k {
        "ENGLAND" => "Inglaterra", "ITALY" => "Itália", "SPAIN" => "Espanha", "FRANCE" => "França", "NETHERLANDS" => "Países Baixos",
        "PORTUGAL" => "Portugal", "BRAZIL" => "Brasil", "ARGENTINA" => "Argentina", "CHILE" => "Chile", "GERMANY" => "Alemanha",
        "US" => "EUA", "JAPAN" => "Japão", "BELGIUM" => "Bélgica", "RUSSIA" => "Rússia", "GREECE" => "Grécia", "TURKEY" => "Turquia",
        "COLOMBIA" => "Colômbia", "CHINA" => "China", "DENMARK" => "Dinamarca", "SCOTLAND" => "Escócia", "KSA" => "Arábia Saudita",
        _ => return None,
    })
}

/// "MÉXICO" / "COREIA DO SUL" → "México" / "Coreia do Sul"
fn title_case(s: &str) -> String {
    s.to_lowercase()
        .split(' ')
        .enumerate()
        .map(|(i, w)| {
            if i > 0 && matches!(w, "de" | "do" | "da" | "dos" | "das" | "e") { return w.to_string(); }
            let mut c = w.chars();
            match c.next() { Some(f) => f.to_uppercase().collect::<String>() + c.as_str(), None => String::new() }
        })
        .collect::<Vec<_>>()
        .join(" ")
}

/// Country.bin: 1420-byte rows, country id = (u64 @0 >> 10) & 0x1ff, Portuguese name @568 (70 bytes).
pub fn parse_countries(d: &[u8]) -> HashMap<u32, String> {
    let mut out = HashMap::new();
    let mut o = 0;
    while o + 1420 <= d.len() {
        let id = ((u64::from_le_bytes(d[o..o + 8].try_into().unwrap()) >> 10) & 0x1ff) as u32;
        let name = cstr(&d[o + 568..o + 638]);
        if !name.is_empty() { out.insert(id, title_case(&name)); }
        o += 1420;
    }
    out
}

#[derive(Clone, Debug)]
struct LeagueInfo { league: String, country: Option<String>, tier: Option<u32> }

fn standard_league(name: &str) -> Option<LeagueInfo> {
    let m = Regex::new(r"^([A-Z]+)_D(\d)_LEAGUE$").unwrap().captures(name)?;
    let country = country_key(&m[1]).map(String::from).unwrap_or_else(|| title_case(&m[1]));
    Some(LeagueInfo { league: format!("{country} — {}ª divisão", &m[2]), country: Some(country), tier: m[2].parse().ok() })
}

/// In-game league names written by FL26 Mod Studio: fl26world.txt in a livecpk root.
fn world_leagues(gi: &GameIndex, countries: &HashMap<u32, String>) -> HashMap<u32, LeagueInfo> {
    let mut out = HashMap::new();
    let num = |line: &str, k: &str| Regex::new(&format!(r"\b{k}=(\d+)")).unwrap().captures(line).and_then(|c| c[1].parse::<u32>().ok());
    let name_re = Regex::new(r"\bname=(.+?)\s*$").unwrap();
    for r in &gi.paths.livecpk_roots {
        let Some(txt) = read_text(&r.join("fl26world.txt")) else { continue };
        for line in txt.lines() {
            if !line.starts_with("league ") { continue; }
            let Some(name) = name_re.captures(line).map(|c| c[1].to_string()) else { continue };
            let Some(cid) = num(line, "cid").filter(|&c| c > 0) else { continue };
            if out.contains_key(&cid) { continue; }
            let country = num(line, "country").and_then(|c| countries.get(&c).cloned());
            out.insert(cid, LeagueInfo { league: name, country, tier: num(line, "tier").filter(|&t| t > 0) });
        }
    }
    out
}

fn leagues_from_competitions(gi: &GameIndex, countries: &HashMap<u32, String>) -> (HashMap<u32, LeagueInfo>, HashMap<String, LeagueInfo>, HashMap<u32, &'static str>) {
    let mut by_team: HashMap<u32, LeagueInfo> = HashMap::new();
    let mut by_name: HashMap<String, LeagueInfo> = HashMap::new();
    let mut continent: HashMap<u32, &'static str> = HashMap::new();
    let world = world_leagues(gi, countries);
    for w in world.values() { by_name.insert(w.league.clone(), w.clone()); }
    let (Some(comp), Some(ent)) = (gi.read("common/etc/pesdb/Competition.bin"), gi.read("common/etc/pesdb/CompetitionEntry.bin")) else { return (by_team, by_name, continent) };
    let mut names: HashMap<u8, String> = HashMap::new();
    let mut o = 0;
    while o + 36 <= comp.len() {
        let raw = &comp[o + 8..o + 36];
        let z = raw.iter().position(|&c| c == 0).unwrap_or(28);
        names.insert(comp[o + 5], raw[..z].iter().map(|&c| c as char).collect());
        o += 36;
    }
    let national_re = Regex::new(r"^(FIFA_WORLD_CUP|EURO$|COPA_AMERICA|AFC_ASIA_CUP|AFRICA_NATIONS_CUP)").unwrap();
    let mut national = HashSet::new();
    let mut world_teams = HashSet::new();
    let mut o = 0;
    while o + 12 <= ent.len() {
        let team = u32::from_le_bytes(ent[o..o + 4].try_into().unwrap());
        let cid = ent[o + 8];
        o += 12;
        let Some(n) = names.get(&cid) else { continue };
        if national_re.is_match(n) { national.insert(team); }
        if let Some(c) = crate::game::continents::continent_of_competition(n) { continent.entry(team).or_insert(c); }
        let in_game = world.get(&(cid as u32)).cloned();
        let is_world = in_game.is_some();
        let Some(info) = in_game.or_else(|| standard_league(n)) else { continue };
        if !is_world { by_name.insert(info.league.clone(), info.clone()); }
        let replace = match by_team.get(&team) {
            None => true,
            Some(prev) => (is_world && !world_teams.contains(&team)) || (!is_world && !world_teams.contains(&team) && info.tier.unwrap_or(9) < prev.tier.unwrap_or(9)),
        };
        if replace { by_team.insert(team, info); }
        if is_world { world_teams.insert(team); }
    }
    for t in national {
        by_team.entry(t).or_insert(LeagueInfo { league: "Seleções".into(), country: Some("Seleções".into()), tier: None });
    }
    (by_team, by_name, continent)
}

/// A competition of Competition.bin with the teams of CompetitionEntry.bin. `world_n` is the league number of an FL26 Mod Studio world
/// file (`league <n> cid=<id>`): the Sider tournament id such a league plays under.
pub struct CompMember { pub id: u32, pub file: String, pub teams: Vec<u32>, pub world_n: Option<u32>, pub world_name: Option<String>, pub world_country: Option<u32>, pub world_tier: u32 }

pub fn competition_members(gi: &GameIndex) -> Vec<CompMember> {
    let (Some(comp), Some(ent)) = (gi.read("common/etc/pesdb/Competition.bin"), gi.read("common/etc/pesdb/CompetitionEntry.bin")) else { return vec![] };
    let mut world_n: HashMap<u32, (u32, Option<String>, Option<u32>, u32)> = HashMap::new();
    let (cid_re, n_re) = (Regex::new(r"cid=(\d+)").unwrap(), Regex::new(r"^league (\d+)").unwrap());
    for r in &gi.paths.livecpk_roots {
        let Some(txt) = read_text(&r.join("fl26world.txt")) else { continue };
        for line in txt.lines() {
            let (Some(n), Some(c)) = (n_re.captures(line), cid_re.captures(line)) else { continue };
            let num = |k: &str| Regex::new(&format!(r"{k}=(\d+)")).unwrap().captures(line).and_then(|c| c[1].parse::<u32>().ok());
            let name = Regex::new(r"name=(.+?)\s*$").unwrap().captures(line).map(|c| c[1].to_string());
            if let (Ok(n), Ok(c)) = (n[1].parse::<u32>(), c[1].parse::<u32>()) { world_n.entry(c).or_insert((n, name, num("country"), num("tier").unwrap_or(1))); }
        }
    }
    let mut names: Vec<(u32, String)> = vec![];
    let mut o = 0;
    while o + 36 <= comp.len() {
        let raw = &comp[o + 8..o + 36];
        let z = raw.iter().position(|&c| c == 0).unwrap_or(28);
        names.push((comp[o + 5] as u32, raw[..z].iter().map(|&c| c as char).collect()));
        o += 36;
    }
    let mut members: HashMap<u32, Vec<u32>> = HashMap::new();
    let mut o = 0;
    while o + 12 <= ent.len() {
        members.entry(ent[o + 8] as u32).or_default().push(u32::from_le_bytes(ent[o..o + 4].try_into().unwrap()));
        o += 12;
    }
    names.into_iter().map(|(id, file)| {
        let mut teams = members.remove(&id).unwrap_or_default();
        teams.sort(); teams.dedup();
        let w = world_n.get(&id).cloned();
        CompMember { id, file, teams, world_n: w.as_ref().map(|w| w.0), world_name: w.as_ref().and_then(|w| w.1.clone()), world_country: w.as_ref().and_then(|w| w.2), world_tier: w.map(|w| w.3).unwrap_or(1) }
    }).collect()
}

pub fn country_name(key: &str) -> Option<&'static str> { country_key(key) }

/// Collar of every game kit from UniformParameter.bin (records of 120 / 96 bytes listed in a table of (offset, size, id)
/// triples that starts at byte 8; the kit file name `u0107p1` is at byte 40 and the collar model at byte 20, the
/// winter collar at 21: checked on Aston Villa / Greece / Hull City against the game). A livecpk copy wins over the game's.
fn game_collars(gi: &GameIndex) -> HashMap<String, u8> {
    let mut files: HashMap<String, [String; 4]> = HashMap::new();
    const NAME: &str = "common/character0/model/character/uniform/team/UniformParameter.bin";
    let mut out = HashMap::new();
    let roots = gi.paths.livecpk_roots.clone();
    for b in [gi.read(NAME), gi.read_opts(NAME, &roots)].into_iter().flatten() {
        let rd = |o: usize| b.get(o..o + 4).map(|x| u32::from_le_bytes(x.try_into().unwrap()) as usize);
        let (mut i, mut start) = (0, b.len());
        while 8 + i * 12 + 12 <= start {
            let (Some(o), Some(s)) = (rd(8 + i * 12), rd(12 + i * 12)) else { break };
            if s == 0 || s > 200 || o + s > b.len() { break }
            start = start.min(o);
            let r = &b[o..o + s];
            if r.len() > 48 && r[40] == b'u' {
                let name = cstr(&r[40..r.len().min(56)]).to_lowercase();
                // number files of the record, 16 bytes each from byte 56 (back, chest, leg, name)
                if r.len() >= 120 { files.insert(name.clone(), std::array::from_fn(|i| cstr(&r[56 + 16 * i..72 + 16 * i]))); }
                out.entry(name).or_insert(r[20]);
            }
            i += 1;
        }
    }
    *NUMBER_FILES.lock().unwrap() = Some(files);
    out
}

/// Kit name (`u0100p1`) to the number files its `UniformParameter.bin` record names (back, chest, leg, name): the English, Serie A… clubs
/// share league sets (`EPL_whi_back`) instead of having `<kit>_back` files of their own.
static NUMBER_FILES: std::sync::Mutex<Option<HashMap<String, [String; 4]>>> = std::sync::Mutex::new(None);

/// File name (without extension) of a game kit's number texture: `part` is back / chest / leg / name.
pub fn number_file(kit: &str, part: &str) -> String {
    let i = match part { "back" => 0, "chest" => 1, "leg" => 2, _ => 3 };
    let named = NUMBER_FILES.lock().unwrap().as_ref().and_then(|m| m.get(&kit.to_lowercase()).map(|f| f[i].clone())).filter(|f| !f.is_empty());
    named.unwrap_or_else(|| format!("{kit}_{part}"))
}

/// Sidebar category of a team. National teams (the game's "Seleções" and any team named after a country) go to "Internacional" and
/// the rest without a country to "Outras equipas"; both are split by continent, whatever is left goes to "Outros".
/// Kit-server folders written by the injector tools (Misc. Editor / MEGA EDITOR: `FLOTPE\<id>_<name>`) or by this app: the first folder name
/// is a root, not a league.
fn injector_folder(parts: &[&str], id: u32) -> bool {
    let root = parts.first().map(|p| p.to_lowercase()).unwrap_or_default();
    matches!(root.as_str(), "flotpe" | "pes21editoraio" | "kitcreator") || parts.last().map(|l| l.starts_with(&format!("{id}_"))).unwrap_or(false)
}

fn categorize(name: &str, country: Option<String>, league: String, tier: Option<u32>, hint: Option<&'static str>, team_country: Option<&str>, injected: bool) -> (String, String, Option<u32>) {
    use crate::game::continents::{continent_of_keyword, continent_of_name};
    let by_name = continent_of_name(name);
    // the game's generic fictional teams ("Titans Classics"…) are filed under England in Team.bin: keep them apart
    let generic = name.trim().ends_with("Classics");
    match country.as_deref() {
        Some("Seleções") => ("Internacional".into(), by_name.or(hint).unwrap_or("Outros").into(), None),
        None if league == "Outras equipas" && by_name.is_some() => ("Internacional".into(), by_name.unwrap().into(), None),
        // a club added by Misc. Editor / MEGA EDITOR that no competition names a country for: file it under the country of its Team.bin row
        None if injected && !generic && team_country.is_some() => {
            (team_country.unwrap().to_string(), league, tier)
        }
        None if league == "Outras equipas" => {
            let c = if generic { None } else { team_country.and_then(continent_of_name).or(hint).or_else(|| continent_of_keyword(name)) };
            ("Outras equipas".into(), c.unwrap_or("Outros").into(), None)
        }
        None => ("Outras equipas".into(), league, tier),
        Some(c) => (c.to_string(), league, tier),
    }
}

pub fn load_teams(gi: &GameIndex) -> Result<Vec<TeamInfo>> {
    let collars = game_collars(gi);
    let tb = gi.read("common/etc/pesdb/Team.bin").ok_or_else(|| anyhow!("Team.bin não encontrado no jogo"))?;
    let teams = parse_team_bin(&tb);
    let kits_root = gi.paths.kits_root.clone();
    let map = kits_root.as_ref().and_then(|k| read_text(&k.join("map.txt"))).map(|t| effective_map(parse_map(&t))).unwrap_or_default();
    let countries = gi.read("common/etc/pesdb/Country.bin").map(|b| parse_countries(&b)).unwrap_or_default();
    let (by_team, by_name, continent_hint) = leagues_from_competitions(gi, &countries);
    let kit_re = Regex::new(r"(?i)uniform/texture/#windx11/u\d+[pg]\d+\.ftex$").unwrap();
    let cpk_kits: HashSet<String> = gi.list_cpk(&kit_re).iter().map(|p| p[KIT_TEX_DIR.len()..p.len() - 5].to_lowercase()).collect();
    let mut out = vec![];
    for (id, name, abbr, cid) in teams {
        let m = map.get(&id);
        let parts: Vec<&str> = m.map(|m| m.folder.split(['\\', '/']).filter(|s| !s.is_empty()).collect()).unwrap_or_default();
        let injected = id >= 65536 || injector_folder(&parts, id);
        let folder_league = if injector_folder(&parts, id) { String::new() } else if parts.len() >= 3 { parts[parts.len() - 2].to_string() } else if parts.len() == 2 { parts[0].to_string() } else { String::new() };
        let mut slots = vec![];
        if let (Some(m), Some(k)) = (m, &kits_root) {
            for s in read_team_folder(&k.join(&m.folder)) {
                slots.push(KitSlotInfo { slot: s.slot, source: "kitserver".into(), file: s.kit_file.map(|p| p.to_string_lossy().into_owned()), config: Some(s.config) });
            }
        }
        // a kit-server folder with only player kits leaves the goalkeeper on the game's own kits: list those too
        let wanted = if slots.is_empty() { "pg" } else if slots.iter().any(|s| s.slot.to_lowercase().starts_with('g')) { "" } else { "g" };
        if !wanted.is_empty() {
            for s in (1..=12).map(|i| format!("p{i}")).chain((1..=4).map(|i| format!("g{i}"))).filter(|s| wanted.contains(&s[..1])) {
                let s = s.as_str();
                let n = kit_tex_name(id, s);
                if cpk_kits.contains(&n) {
                    let config = collars.get(&n).map(|&c| BTreeMap::from([("Collar".to_string(), c.to_string()), ("WinterCollar".to_string(), c.to_string())]));
                    slots.push(KitSlotInfo { slot: s.into(), source: "game".into(), file: Some(format!("{KIT_TEX_DIR}{n}.ftex")), config });
                }
            }
        }
        let from_comp = by_team.get(&id);
        let league = if !folder_league.is_empty() { folder_league } else { from_comp.map(|c| c.league.clone()).unwrap_or_else(|| "Outras equipas".into()) };
        let info = by_name.get(&league).or(if Some(&league) == from_comp.map(|c| &c.league) { from_comp } else { None });
        let country = info.and_then(|i| i.country.clone()).or_else(|| from_comp.and_then(|c| c.country.clone()));
        let (country, league, tier) = categorize(&name, country, league, info.and_then(|i| i.tier), continent_hint.get(&id).copied(), countries.get(&cid).map(String::as_str), injected);
        out.push(TeamInfo {
            id, name, abbr,
            country,
            tier,
            league,
            kit_folder: m.map(|m| m.folder.clone()),
            managed_by_us: m.map(|m| m.ours).unwrap_or(false),
            slots,
            has_emblem: EMBLEM_SUFFIXES.iter().any(|s| gi.exists(&emblem_path(id, s))),
        });
    }
    Ok(out)
}
