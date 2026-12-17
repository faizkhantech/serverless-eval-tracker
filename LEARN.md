# Is project ko samajhne ki guide (Hinglish)

Yeh file aapke padhne ke liye hai, taaki interview mein har cheez apne shabdon mein samjha sako.
Upar se neeche padho; har section 5-10 minute ka hai.

---

## 1. Project ek line mein

"Agent ke eval run ki file S3 par upload karo; AWS khud usko score karke database mein daal deta hai, aur ek API
se result mil jaata hai. Koi server nahi chalana padta. Pura setup Terraform code se banta hai."

Ethara mein aap agents ke trajectories aur rewards ke saath kaam karte ho. Yeh project wahi kaam cloud par
dikhata hai: **eval results ko serverless pipeline se process karna.**

---

## 2. Flow: file upload se result tak

1. Aap `runs/swe-agent-v3.jsonl` file **S3 bucket** mein upload karte ho.
2. S3 ek **event** bhejta hai: "nayi file aayi".
3. Woh event **Lambda `ingest`** ko chalata hai. Yeh file padhta hai, har line (ek task) dekhta hai, aur
   pass rate, average reward aur average steps nikaalta hai.
4. Result **DynamoDB** table mein ek row ban kar save ho jaata hai (`run_id` uski key hai).
5. Koi `GET /runs` call karta hai to **API Gateway** request **Lambda `api`** ko deta hai, jo DynamoDB se padh
   kar JSON lauta deta hai.
6. Agar `ingest` crash ho jaaye, Lambda 2 baar aur try karta hai; phir bhi fail ho to event **SQS dead-letter
   queue** mein chala jaata hai, taaki baad mein dekh sako. Kuch bhi chupke se gum nahi hota.

---

## 3. Har AWS service, simple bhasha mein

| Service | Kya hai | Is project mein kaam |
|---|---|---|
| **S3** | Files rakhne ki jagah (object storage) | Run files yahan upload hoti hain. Bucket private hai aur files encrypted |
| **Lambda** | Code jo sirf zaroorat par chalta hai; server aap nahi sambhalte | `ingest` (score karna) aur `api` (result dena) |
| **DynamoDB** | NoSQL key-value database | Har run ka summary, `run_id` se dhoondha jaata hai |
| **API Gateway (HTTP API)** | Internet se aane wali HTTP request ko Lambda tak pahunchata hai | `GET /runs` aur `GET /runs/{id}`; throttling bhi lagi hai |
| **SQS** | Message queue | Fail hue events ka "dead-letter queue" |
| **IAM** | Kaun kya kar sakta hai (permissions) | Har Lambda ka apna role, sirf utni permission jitni zaroori hai |
| **CloudWatch Logs** | Logs | Lambda mein `print()` karo to yahan dikhta hai |
| **Terraform** | Infrastructure as Code: AWS resources code se banana | `terraform apply` sab bana deta hai, `terraform destroy` sab hata deta hai |
| **GitHub Actions + OIDC** | CI/CD | Har push par tests aur Terraform check; deploy bina AWS key save kiye |

---

## 4. Har file kya karti hai

| File | Kya hai |
|---|---|
| `src/eval_tracker/scoring.py` | Asli logic: JSONL padhna, galat line pakadna, pass rate/reward/steps nikaalna. Isme AWS nahi hai, isliye test karna aasaan hai |
| `src/eval_tracker/ingest.py` | Lambda #1. S3 event se bucket/key nikaalta hai, file padhta hai, score karke DynamoDB mein `put_item` karta hai |
| `src/eval_tracker/api.py` | Lambda #2. Ek run ke liye `get_item`, sab runs ke liye `scan` (pages follow karke) |
| `infra/main.tf` | Saare AWS resources: bucket, table, 2 Lambdas, IAM roles, SQS DLQ, API Gateway, S3 se Lambda ka trigger |
| `infra/github_oidc.tf` | Optional: GitHub Actions ko bina key ke deploy karne dena |
| `infra/variables.tf`, `outputs.tf` | Settings (region, naam) aur deploy ke baad milne wali values (bucket naam, API URL) |
| `tests/` | moto (nakli AWS) par poora flow test: upload, score, API |
| `.github/workflows/ci.yml` | Har push par lint, tests, `terraform validate` |
| `.github/workflows/deploy.yml` | Haath se chalane wala deploy (OIDC se) |

**Padhne ka order:** `scoring.py`, phir `ingest.py`, phir `api.py`, phir `infra/main.tf` (upar se neeche, har
block ke upar comment hai), phir `tests/test_pipeline.py`.

---

## 5. Khud chala kar dekho (AWS account ke bina)

```bash
cd ~/Desktop/Personal/projects/serverless-eval-tracker
uv sync
uv run pytest -q          # 11 tests: nakli AWS par poora flow
```

Phir `sample/swe-agent-v3.jsonl` mein ek line badlo (jaise `"passed": false`) aur
`tests/test_pipeline.py` ka pehla test dobara chalao; dekho pass rate kaise badalta hai.

## 6. Asli AWS par chalana (jab account ho)

README ka "Deploy to your own AWS account" section follow karo. Free Tier mein aa jaata hai. **Kaam khatam hone
par `terraform destroy` zaroor chalana**, taaki kuch chalta na rahe.
Pehle AWS Billing mein ek **budget alert** (jaise $1) laga lena, achhi aadat hai.

---

## 7. Interview mein poochhe jaane wale sawaal

**Q: Serverless kyun? EC2 kyun nahi?**
Files kabhi-kabhi aati hain. EC2 24 ghante chalta aur paisa lagta; Lambda sirf file aane par chalta hai aur
per-request paisa lagta hai. Server ko patch ya scale karne ka jhanjhat bhi nahi.

**Q: DynamoDB kyun, RDS (Postgres) kyun nahi?**
Hume sirf `run_id` se ek row chahiye ya sab rows ki list. Iske liye key-value DB kaafi hai. On-demand billing
mein idle cost zero hai. Joins ya complex queries chahiye hoti to RDS lete.

**Q: Lambda fail ho jaaye to?**
S3 Lambda ko async chalata hai. Lambda khud 2 baar retry karta hai, phir event SQS dead-letter queue mein chala
jaata hai (14 din rehta hai). Galat file crash nahi karti: log karke skip hoti hai.

**Q: Same file do baar aa gayi to?**
`run_id` file ke naam se banta hai, to dobara likhne par wahi row overwrite hoti hai. Duplicate nahi banta,
isliye pipeline idempotent hai.

**Q: Recursive loop ka khatra?**
Agar Lambda result wapas usi bucket mein likhta, to nayi file phir Lambda chala deti aur loop ban jaata. Yahan
result DynamoDB mein jaata hai, aur trigger bhi sirf `runs/` prefix aur `.jsonl` suffix par hai.

**Q: Security kaise sambhali?**
Bucket ka public access block hai, files encrypted hain. Har Lambda ka alag IAM role hai: `ingest` sirf `runs/*`
padh sakta hai aur table mein likh sakta hai; `api` sirf padh sakta hai. GitHub ko AWS key nahi di: OIDC se
thodi der ke liye credentials milte hain, aur sirf `main` branch ko.

**Q: DynamoDB mein float kyun nahi rakha?**
boto3 DynamoDB mein Python `float` accept nahi karta (Decimal chahiye). Isliye 4 decimal tak string rakha aur
API mein wapas number banaya.

**Q: Scale kaise karega?**
Lambda apne aap parallel chalta hai; DynamoDB on-demand khud scale hota hai. Bahut zyada runs hon to `scan` ki
jagah ek GSI (secondary index) ya pagination wala API banate.

**Q: Bina AWS ke test kaise kiya?**
moto library AWS ki nakal memory mein banati hai. Tests asli boto3 calls karte hain, bas woh nakli AWS par
jaati hain. Koi kharcha nahi, koi account nahi.

---

## 8. Aage kya seekh sakte ho (optional)

- Lambda mein **AWS Lambda Powertools** (structured logging, tracing)
- **X-Ray** se request trace karna
- Terraform state ko **S3 backend** mein rakhna (team mein kaam ke liye)
- API par **auth** (API key ya Cognito)
- Results ko **Athena/QuickSight** se dashboard mein dikhana
