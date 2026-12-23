# 山嵐旅宿 Aura Villa

Web App Design 5 的 Flask + PostgreSQL 訂房實作。首頁可預訂客房、查看住宿日期、依住房狀態篩選紀錄，並於送出時再次確認空房。

本專案供課堂示範使用。所有範例姓名與電話均為虛構，請勿輸入真實個資。

[桌面首頁](docs/desktop.png) · [手機畫面](docs/mobile.png) · [新增訂單後](docs/booking.png)

## Windows 快速開始

1. 如果使用 ZIP，先按右鍵選「解壓縮全部」。進入 `AuraVilla` 資料夾，雙擊 **`start.bat`**。
2. 首次使用需要網路下載 Python 套件。啟動程式會建立獨立的 PostgreSQL 資料庫，放入 12 間客房與 8 筆示範訂單。請等候瀏覽器自動開啟。
3. 若瀏覽器沒有開啟，請複製視窗中的本機網址。預設為 `http://127.0.0.1:5000/`，連接埠已被占用時會改用其他可用埠。
4. 使用期間請保持視窗開啟。結束時回到視窗按 **Ctrl+C**，下次雙擊同一份 `start.bat` 會保留訂單。

環境已在 Windows、Python 3.12、PostgreSQL 19 測試。若換電腦，請先安裝 Python 3.12 和 PostgreSQL 伺服器及命令列工具。啟動檔會尋找 Anaconda 或 PATH 的 Python，並從 PATH 或 PostgreSQL 標準安裝目錄尋找資料庫程式。

> 本機啟動檔只開放 127.0.0.1，另建專案專用的 `.local` 目錄，不會使用原有 PostgreSQL 服務或修改既有資料庫。此目錄包含本機密碼、虛擬環境與訂單資料，已列入 `.gitignore`，請勿分享或上傳。

## 示範一筆訂房

- 保留預設的入住與退房日期，從可用清單選客房，例如初次啟動時的「J2 北極熊」。
- 輸入「示範旅客」和「0000-000-000」，按「確認訂房」。成功後會顯示訂單編號和住宿晚數，新訂單在清單最上方。
- 重新整理後訂單不會重複。相同日期的已訂房間會顯示「已預訂」，改選退房日作為下一次入住日即可再次預訂該房間，前提是沒有別的訂單。
- 依台北日期判斷「待入住」、「入住中」或「已退房」。每筆可訂一間、1 至 30 晚，入住日最早為今天。電話保存在資料庫，清單不顯示電話。僅獨立本機示範模式會顯示完整範例姓名。

![山嵐旅宿本機訂房首頁](docs/desktop.png)

## 用 pgAdmin 核對本機資料

先執行 `start.bat`。在 pgAdmin 的 Servers 選擇 Register → Server，名稱可填「Aura Villa Local」。主機填 `127.0.0.1`，連接埠依啟動視窗的 PostgreSQL 那一行，預設為 `55432`。維護資料庫為 `hotel`，使用者為 `villa`。密碼由首次啟動隨機產生，可從本機專案的 `.local/postgres.pass` 讀取。請勿將密碼放入文件或截圖。

連線後在 hotel 的 Query Tool 執行下列查詢，對照畫面上的訂單編號、房號、入住日期、退房日期與晚數。

```sql
SELECT o.book_id, o.booked_rooms, o.check_in_date, o.check_out_date,
       COUNT(r.room_date) AS room_nights
FROM public."BookOrder" AS o
LEFT JOIN public."BookRoom" AS r ON r.book_id = o.book_id
GROUP BY o.book_id
ORDER BY o.book_id DESC
LIMIT 10;
```

## 程式與資料庫

| 檔案 | 用途 |
| --- | --- |
| `app.py` | Flask 路由、資料驗證、查詢與訂房交易 |
| `templates/index.html` | 五個訂房欄位、依狀態篩選、分頁與成功提示 |
| `static/` | 響應式版面、向量插圖、圖示及空房查詢 |
| `schema.sql` | 與課程資料表相容的最小結構及客房清單 |
| `init_db.py` | 建立缺少的表與客房，可選擇加入示範訂單 |
| `local_demo.py`、`start.bat` | 獨立本機資料庫、Python 環境及網站啟動 |
| `tests/test_booking.py` | 使用暫時 PostgreSQL 資料庫的整合測試 |
| `requirements.txt`、`.env.example`、`.gitignore` | 套件版本、環境變數範本、排除本機檔案 |
| `render.yaml`、`Dockerfile` | 日後選用的部署設定 |

`GET /` 從 `"BookOrder"` 讀取訂單，從 `"Room"` 取得房號與房名。`GET /availability` 接收 `check_in` 和 `check_out`，查詢該時段已訂客房。`POST /book` 接收 `check_in`、`check_out`、`name`、`phone`、`room` 與 CSRF 驗證碼。`GET /health` 檢查三張表是否可讀。

送出訂單時，程式先鎖住所選房間的資料列，再確認日期沒有重疊。以參數化 SQL 新增一筆 `"BookOrder"`，把房號存進 `booked_rooms` 陣列，在 `"BookRoom"` 依每晚新增紀錄。以上寫入在同一個交易內完成，失敗時一併回復。退房日不計入住宿晚數。

## 另接課堂用的 PostgreSQL

一般本機示範不必進行這一節。若要接到自己的課堂測試資料庫，請使用獨立副本，避免改動正式資料。

1. 在專案根目錄開啟 PowerShell，建立環境並複製範本。已有 `.env` 時保留原檔。

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   ```

2. 在私有的 `.env` 填入下列兩個變數，請勿加入版本控制。

   | 名稱 | 用途 |
   | --- | --- |
   | `DATABASE_URL` | PostgreSQL 連線字串，指定要使用的練習資料庫 |
   | `SECRET_KEY` | Flask 簽署工作階段的隨機密鑰，請自行產生並保密 |

   可用 `python -c "import secrets; print(secrets.token_hex(32))"` 在自己的電腦產生密鑰。

3. 若使用空白資料庫，先執行 `.\.venv\Scripts\python.exe init_db.py --sample`。若已自行還原課堂的 `auravilla.sql` 且三張表與房間資料齊備，即可略過初始化。請勿在還原原始備份前先建同名資料表。
4. 執行 `.\.venv\Scripts\python.exe -m flask --app app run`。這個模式會遮蔽清單內的部分姓名。原始備份與住客資料未隨本專案分發。

## 自動測試

完成首次本機啟動後，在專案根目錄的 PowerShell 執行以下指令。測試會另建暫存資料庫，結束後關閉並清理，不會寫入示範訂單庫。

```powershell
.\.local\venv\Scripts\python.exe -m unittest discover -s tests -v
```

測試涵蓋初始化、寫入與重新整理、重疊與銜接日期、輸入驗證與 CSRF、同房並發預訂、課堂多房訂單、姓名遮蔽與 HTML 跳脫、狀態篩選。

## 部署到 Render

從 `elva-le/webclass` 部署時，請使用儲存庫根目錄的 [render.yaml](../render.yaml)。它指定網站的 Root Directory 為 `AuraVilla`，只執行訂房專案。若單獨取出 `AuraVilla` 作為另一個儲存庫的根目錄，才使用資料夾內的 `render.yaml`。

| Render 手動建立 Web Service | 設定 |
| --- | --- |
| 平台 | Render Python 3 Web Service 與同區的 Render Postgres |
| 分支與地區 | main、Singapore |
| Root Directory | `AuraVilla` |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `python init_db.py --sample && gunicorn app:app` |
| 環境變數 | `DATABASE_URL`、`SECRET_KEY`、`PYTHON_VERSION` |
| 健康檢查 | `/health` |

- **手動部署**時，在 Render 的環境設定中使用資料庫的 Internal Database URL 和獨立產生的密鑰。請指定專案專用的資料庫，啟動命令會建立所需資料表。若改用 pgAdmin，請使用外部主機全名、Render 提供的連線參數和 SSL require。
- **Blueprint** 可讀取專案的 `render.yaml`。設定檔指定免費規格，啟動命令會先執行 `python init_db.py --sample`，再執行 `gunicorn app:app`。只有空的訂單表會加入示範訂單。預設停用資料庫外部連線，日後如需從 pgAdmin 連線，先在資料庫網路設定允許自己目前的公用 IP。建立前請核對平台當下方案與費用。
- **Docker 選作**可在 `AuraVilla` 目錄內用 `docker build -t aura-villa .` 建置。使用容器可連線的專用測試資料庫，再執行 `docker run --rm -p 127.0.0.1:8000:8000 --env-file .env aura-villa`。容器會在指定的資料庫初始化三張表與空表範例。
- 若日後需提交完整的線上部署作業，另附 GitHub 專案網址、Render 公開網址、Render 顯示 Live 的截圖，以及 pgAdmin 連上 Render 後的查詢畫面。截圖請遮住密碼、連線字串與個資。`docs/` 中的是實際本機畫面。

設定參考 [Render 部署 Flask](https://render.com/docs/deploy-flask)、[Blueprint 設定格式](https://render.com/docs/blueprint-spec)、[PostgreSQL 連線方式](https://render.com/docs/postgresql-creating-connecting)。
