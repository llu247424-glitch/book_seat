/**
 * 将数据导出为 CSV 文件并下载
 * @param {string} filename - 文件名（不含扩展名）
 * @param {string[]} headers - 列标题
 * @param {string[][]} rows - 数据行，每行是一个字符串数组
 */
export function exportCSV(filename, headers, rows) {
  const BOM = '﻿' // UTF-8 BOM，确保 Excel 正确识别中文
  const csvContent = [
    headers.join(','),
    ...rows.map(row => row.map(cell => `"${String(cell).replace(/"/g, '""')}"`).join(',')),
  ].join('\n')

  const blob = new Blob([BOM + csvContent], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${filename}.csv`
  a.click()
  URL.revokeObjectURL(url)
}
