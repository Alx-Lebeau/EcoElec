--[[
Sections et parties d'un module dans les slides.

Une slide intercalaire ouvre une section :

  ## L'optimum de court terme {.intercalaire}

Une slide ouvre une partie (sous-section) avec l'attribut `partie` sur son titre :

  ## Un système physique {partie="Système physique"}

Une partie vaut pour les slides suivantes du même module, jusqu'à la suivante.
Une section vaut jusqu'à l'intercalaire suivante, ou jusqu'à une slide de classe
`.hors-section` (« À retenir », par exemple), qui la ferme.

Chaque slide d'une partie reçoit :
  - `data-partie` : étiquette au-dessus du titre (section en cours, puis partie) ;
  - `style="--partie: i; --parties: n"` : rang de la partie et nombre de parties
    du module, pour la barre de progression par partie (commun/slides.scss).
Chaque intercalaire reçoit `data-section` (« Section k ») et, sous son titre, la
liste des parties de sa section (`.sommaire-section`).

Le décompte repart à zéro à chaque module (marqueur `.ecoelec-module` posé par
`ecoelec generer`). Exécuté au stade pre-ast, avant marques.lua qui retire ces
marqueurs.
--]]

local MARKER = "ecoelec-module"
local SEPARATOR = " · "

-- Les étiquettes sont des attributs, hors de portée de typographie.lua : espaces
-- insécables posées ici (insécable avant « : », fine insécable avant « ; ! ? »).
local function typography(text)
  text = text:gsub(" :", "\u{00A0}:")
  text = text:gsub(" ([;!?])", "\u{202F}%1")
  return text
end

local function is_marker(b)
  return b.t == "Div" and b.classes:includes(MARKER)
end

local function is_slide(b)
  return b.t == "Header" and b.level == 2
end

local function is_section(b)
  return is_slide(b) and b.classes:includes("intercalaire")
end

-- Découpe les blocs de premier niveau en segments, un par module.
local function segments(blocks)
  local result, current = {}, {}
  for _, b in ipairs(blocks) do
    if is_marker(b) and #current > 0 then
      table.insert(result, current)
      current = {}
    end
    table.insert(current, b)
  end
  table.insert(result, current)
  return result
end

-- Annote les slides d'un module ; renvoie ses blocs, sommaires des sections insérés.
local function annotate(blocks)
  -- Premier passage : parties du module dans l'ordre d'apparition, et parties de
  -- chaque section.
  local order, rank = {}, {}
  local sections, section = {}, nil
  for _, b in ipairs(blocks) do
    if b.t == "Header" and b.level == 1 then
      section = nil
    elseif is_section(b) then
      section = { title = pandoc.utils.stringify(b.content), parties = {} }
      table.insert(sections, section)
    elseif is_slide(b) then
      if b.classes:includes("hors-section") then
        section = nil
      end
      local name = b.attributes["partie"]
      if name then
        if not rank[name] then
          table.insert(order, name)
          rank[name] = #order
        end
        if section and not section.parties[name] then
          section.parties[name] = true
          table.insert(section.parties, name)
        end
      end
    end
  end
  if #order == 0 and #sections == 0 then
    return blocks
  end
  -- Second passage : chaque slide porte sa section et sa partie.
  local result = {}
  local current, k = nil, 0
  section = nil
  for _, b in ipairs(blocks) do
    table.insert(result, b)
    if b.t == "Header" and b.level == 1 then
      current, section = nil, nil
    elseif is_section(b) then
      k = k + 1
      current, section = nil, sections[k]
      b.attributes["data-section"] = "Section " .. k
      if #section.parties > 0 then
        local items = {}
        for _, name in ipairs(section.parties) do
          table.insert(items, { pandoc.Plain(pandoc.Str(name)) })
        end
        table.insert(result, pandoc.Div({ pandoc.BulletList(items) }, pandoc.Attr("", { "sommaire-section" })))
      end
    elseif is_slide(b) then
      if b.classes:includes("hors-section") then
        section = nil
      end
      if b.attributes["partie"] then
        current = b.attributes["partie"]
        b.attributes["partie"] = nil
      end
      if current then
        local label = section and (section.title .. SEPARATOR .. current) or current
        b.attributes["data-partie"] = typography(label)
        b.attributes["style"] = string.format("--partie: %d; --parties: %d", rank[current], #order)
      end
    end
  end
  return result
end

function Pandoc(doc)
  local blocks = {}
  for _, segment in ipairs(segments(doc.blocks)) do
    for _, b in ipairs(annotate(segment)) do
      table.insert(blocks, b)
    end
  end
  doc.blocks = blocks
  return doc
end
