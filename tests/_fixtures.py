"""Small synthetic inputs generated locally; no forum archive is required."""
from pathlib import Path
from openpyxl import Workbook
import io
import zipfile
import xml.etree.ElementTree as ET


def cached_values(path, values):
    """Insert deliberate cached values for cache-parser tests, without recalculation."""
    namespace = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    original = Path(path).read_bytes()
    output = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(original)) as source, zipfile.ZipFile(output, 'w') as target:
        for entry in source.infolist():
            data = source.read(entry.filename)
            if entry.filename == 'xl/worksheets/sheet1.xml':
                sheet = ET.fromstring(data)
                for cell in sheet.iter(namespace + 'c'):
                    if cell.get('r') in values:
                        node = cell.find(namespace + 'v')
                        if node is None:
                            node = ET.SubElement(cell, namespace + 'v')
                        node.text = str(values[cell.get('r')])
                data = ET.tostring(sheet, encoding='utf-8')
            target.writestr(entry, data)
    Path(path).write_bytes(output.getvalue())


def workbook(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    sheet = book.active
    sheet.title = 'Sheet1'
    sheet['N5'] = 42
    sheet['O6'] = 'placeholder'
    for row in range(1, 31):
        sheet[f'B{row}'] = row * 100
    book.save(path)
    book.close()
    return path


CONVENTIONS = (' Write formulas only in the listed output cells; preserve all input values.'
               ' Use canonical Excel formula syntax with comma separators.')
TASKS = [
    {'id': 'synthetic-ratings', 'initial': 'initial.xlsx',
     'instruction': 'Rate nonnegative integers in B1:B30 using the stated size bands.' + CONVENTIONS,
     'output_cells': [{'sheet': 'Sheet1', 'cell': f'C{i}'} for i in range(1, 31)]},
    {'id': 'synthetic-count', 'initial': 'initial.xlsx',
     'instruction': 'Count blank cells in A1:A9. Return zero when no cells are blank.' + CONVENTIONS,
     'output_cells': [{'sheet': 'Sheet1', 'cell': 'B1'}]},
]
