import {
  BorderStyle, Document, HeightRule, Packer, Paragraph, Table, TableCell, TableLayoutType, TableRow,
  TextRun, VerticalAlign, WidthType,
} from 'docx'

export async function exportVocabCardDocx(name: string, sheets: { label: string; groups: string[][] }[]) {
  const none = { style: BorderStyle.NONE }
  const solid = { style: BorderStyle.SINGLE, size: 5, color: '333333' }
  const dashed = { style: BorderStyle.DASHED, size: 4, color: '777777' }
  const groupSeparator = { style: BorderStyle.SINGLE, size: 4, color: '999999' }
  const widths = [2570, 2760, 2570, 2760]
  const text = (value: string, size: number) => new TextRun({ text: value, size, font: '宋体' })

  function promptCell(value: string, width: number) {
    return new TableCell({
      width: { size: width, type: WidthType.DXA },
      verticalAlign: VerticalAlign.CENTER,
      children: [new Paragraph({ children: [text(value, 20)], spacing: { after: 0 } })],
    })
  }

  function gridCell(width: number, filled: boolean) {
    return new TableCell({
      width: { size: width, type: WidthType.DXA },
      verticalAlign: VerticalAlign.CENTER,
      margins: { left: 65, right: 65 },
      children: filled ? Array.from({ length: 4 }, (_, index) => new Paragraph({
        children: [text(' ', 4)],
        spacing: { before: 0, after: 0, line: index ? 165 : 32, lineRule: 'exact' },
        border: { bottom: index === 1 || index === 2 ? dashed : solid, between: dashed },
      })) : [new Paragraph('')],
    })
  }

  const doc = new Document({
    sections: sheets.map((sheet, index) => ({
      properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 450, bottom: 450, left: 450, right: 450 } } },
      children: [
        new Paragraph({ children: [text(name, 32)], spacing: { after: 110 } }),
        new Paragraph({ children: [text(`${sheet.label}　姓名 ______　日期 ______　${index + 1}/${sheets.length}`, 20)], spacing: { after: 110 } }),
        ...sheet.groups.flatMap(group => {
          const rows = Math.ceil(group.length / 2)
          const table = new Table({
            width: { size: 10660, type: WidthType.DXA }, columnWidths: widths, layout: TableLayoutType.FIXED,
            borders: { top: groupSeparator, bottom: none, left: none, right: none, insideHorizontal: none, insideVertical: none },
            rows: Array.from({ length: rows }, (_, i) => {
              const right = group[i + rows]
              return new TableRow({
                cantSplit: true, height: { value: 750, rule: HeightRule.ATLEAST },
                children: [
                  promptCell(`${i + 1}. ${group[i]}`, widths[0]), gridCell(widths[1], true),
                  promptCell(right ? `${i + rows + 1}. ${right}` : '', widths[2]), gridCell(widths[3], !!right),
                ],
              })
            }),
          })
          return [table, new Paragraph({ children: [text(' ', 4)], spacing: { after: 0, line: 65, lineRule: 'exact' } })]
        }),
      ],
    })),
  })
  const url = URL.createObjectURL(await Packer.toBlob(doc))
  const link = document.createElement('a')
  link.href = url
  link.download = `${name}-单词卡.docx`
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 10_000)
}
