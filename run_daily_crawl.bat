@echo off
chcp 65001 > nul
cd /d "c:\Users\USER\Documents\경매"
echo [%date% %time%] 새벽 04:00 정기 대법원 경매 매각결과 크롤링 시작 >> "c:\Users\USER\Documents\경매\data\crawl_schedule.log"
"C:\Users\USER\.local\bin\python3.14.exe" "c:\Users\USER\Documents\경매\live_court_collector.py" >> "c:\Users\USER\Documents\경매\data\crawl_schedule.log" 2>&1
echo [%date% %time%] 정기 크롤링 완료 >> "c:\Users\USER\Documents\경매\data\crawl_schedule.log"

