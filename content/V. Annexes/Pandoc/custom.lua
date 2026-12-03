-- custom.lua
--
-- 1. Make Word tables use automatic column widths.
-- 2. Convert HTML <sub>...</sub> and <sup>...</sup> into native
--    Pandoc Subscript and Superscript elements for DOCX output.

-- ============================================================
-- TABLE AUTOFIT
-- ============================================================

function Table(t)
  local colspecs = t.colspecs

  for i, spec in ipairs(colspecs) do
    colspecs[i] = {spec[1], 0} -- Keep alignment; width 0 = automatic.
  end

  t.colspecs = colspecs
  return t
end

-- ============================================================
-- HTML SUBSCRIPT / SUPERSCRIPT CONVERSION
-- ============================================================

local function get_html_tag(inline)
  if inline.t ~= "RawInline" or inline.format ~= "html" then
    return nil
  end

  local raw = inline.text
  local closing, name

  -- Lua patterns do not support regex alternation, so test each tag.
  closing, name = raw:match("^%s*<%s*(/?)%s*(sub)%f[%W]")
  if not name then
    closing, name = raw:match("^%s*<%s*(/?)%s*(sup)%f[%W]")
  end

  if not name then
    return nil
  end

  if closing == "/" then
    return "close:" .. name
  else
    return "open:" .. name
  end
end

local function convert_inline_tags(inlines)
  local result = pandoc.List()
  local i = 1

  while i <= #inlines do
    local current = inlines[i]
    local tag = get_html_tag(current)

    if tag and tag:match("^open:") then
      local tag_name = tag:match("^open:(.+)$")
      local depth = 1
      local j = i + 1

      -- Find the matching closing tag, accounting for nested same-type tags.
      while j <= #inlines and depth > 0 do
        local candidate_tag = get_html_tag(inlines[j])

        if candidate_tag == "open:" .. tag_name then
          depth = depth + 1
        elseif candidate_tag == "close:" .. tag_name then
          depth = depth - 1
        end

        if depth > 0 then
          j = j + 1
        end
      end

      if depth == 0 then
        local content = pandoc.List()

        for k = i + 1, j - 1 do
          content:insert(inlines[k])
        end

        -- Recursively process nested subscript/superscript tags.
        content = convert_inline_tags(content)

        if tag_name == "sub" then
          result:insert(pandoc.Subscript(content))
        else
          result:insert(pandoc.Superscript(content))
        end

        i = j + 1
      else
        -- Preserve unmatched opening tags rather than dropping content.
        result:insert(current)
        i = i + 1
      end
    else
      result:insert(current)
      i = i + 1
    end
  end

  return result
end

-- Apply to paragraphs, headings, captions, table cells, and other inline content.
function Inlines(inlines)
  return convert_inline_tags(inlines)
end

