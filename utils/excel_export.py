

from datetime import datetime
import os


import sys
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

import config

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    EXCEL_AVAILABLE = True
except ImportError:
    EXCEL_AVAILABLE = False


class ExcelExporter:
    
    def __init__(self):
        if EXCEL_AVAILABLE:
            self.header_font = Font(bold=True, color='FFFFFF')
            self.header_fill = PatternFill('solid', fgColor='4472C4')
            self.green_font = Font(color='008000')
            self.red_font = Font(color='FF0000')
    
    def export(self, shared_state, strategies, start_date, end_date):
        if not EXCEL_AVAILABLE:
            print("⚠️ openpyxl not installed - pip install openpyxl")
            return
        
        wb = Workbook()
        self._create_summary(wb, shared_state, strategies, start_date, end_date)
        self._create_trades(wb, shared_state.all_trades)
        
        os.makedirs(config.RESULTS_FOLDER, exist_ok=True)
        filename = f"{config.RESULTS_FOLDER}/backtest_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        wb.save(filename)
        print(f"\n📁 Results saved to {filename}")
    
    def _create_summary(self, wb, shared_state, strategies, start_date, end_date):
        ws = wb.active
        ws.title = "Summary"
        
        stats = shared_state.get_statistics()
        
        data = [
            ["XAUUSD BACKTEST", ""],
            ["Period", f"{start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}"],
            ["", ""],
            ["Initial Balance", f"${stats['initial_balance']:,.2f}"],
            ["Final Balance", f"${stats['final_balance']:,.2f}"],
            ["Profit", f"${stats['total_profit']:,.2f}"],
            ["Return", f"{stats['return_pct']:.2f}%"],
            ["", ""],
            ["Total Trades", stats['total_trades']],
            ["Win Rate", f"{stats['win_rate']:.1f}%"],
        ]
        
        for row_idx, (label, value) in enumerate(data, 1):
            ws.cell(row=row_idx, column=1, value=label)
            ws.cell(row=row_idx, column=2, value=value)
        
        ws.column_dimensions['A'].width = 20
        ws.column_dimensions['B'].width = 30
    
    def _create_trades(self, wb, trades):
        ws = wb.create_sheet("Trades")
        
        headers = ["Case", "Date", "Time", "Entry", "SL", "TP", "Lot", 
                   "Exit Date", "Exit Time", "Exit", "Result", "Profit"]
        
        for col, h in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=h)
            cell.font = self.header_font
            cell.fill = self.header_fill
        
        for row_idx, t in enumerate(trades, 2):
            ws.cell(row=row_idx, column=1, value=t.get('case_type', ''))
            ws.cell(row=row_idx, column=2, value=t.get('entry_date', ''))
            ws.cell(row=row_idx, column=3, value=t.get('entry_time', ''))
            ws.cell(row=row_idx, column=4, value=t.get('entry_price', 0))
            ws.cell(row=row_idx, column=5, value=t.get('stop_loss', 0))
            ws.cell(row=row_idx, column=6, value=t.get('take_profit', 0))
            ws.cell(row=row_idx, column=7, value=t.get('lot_size', 0))
            ws.cell(row=row_idx, column=8, value=t.get('exit_date', ''))
            ws.cell(row=row_idx, column=9, value=t.get('exit_time', ''))
            ws.cell(row=row_idx, column=10, value=t.get('exit_price', ''))
            ws.cell(row=row_idx, column=11, value=t.get('exit_reason', ''))
            
            profit = t.get('profit')
            cell = ws.cell(row=row_idx, column=12, value=round(profit, 2) if profit else '')
            if profit and profit > 0:
                cell.font = self.green_font
            elif profit and profit < 0:
                cell.font = self.red_font
        
        for col in range(1, 13):
            ws.column_dimensions[chr(64 + col)].width = 12
