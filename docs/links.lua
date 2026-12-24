-- End directives before Pandoc emits the following paragraph or heading.
function RawBlock(block)
  if block.format == "rst" then
    block.text = block.text:gsub("\n*$", "") .. "\n\n"
    return block
  end
end

-- Cross-references stay relative to the manual in HTML and other Sphinx builds.
function Link(link)
  local page = link.target:match("^([%w_-]+)%.org$")
    or link.target:match("^file:([%w_-]+)%.org$")
  if page then
    local title = pandoc.utils.stringify(link.content)
    return pandoc.RawInline("rst", ":doc:`" .. title .. " <" .. page .. ">`")
  end
end
