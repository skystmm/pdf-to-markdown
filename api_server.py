#!/usr/bin/env python3
"""
PDF to Markdown API Server

用于飞书/钉钉机器人或第三方系统调用 PDF 转换服务。

启动:
    python api_server.py --port 8000

调用示例:
    curl -X POST -F "file=@report.pdf" http://localhost:8000/convert
    curl -X POST -F "file=@report.pdf" -F "ocr=true" http://localhost:8000/convert
"""

import os
import argparse
import uvicorn
from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.responses import FileResponse
from pdf_to_markdown import convert_pdf_to_markdown, load_config

app = FastAPI(title="PDF to Markdown API")
UPLOAD_DIR = "/tmp/pdf_uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.post("/convert")
async def convert(
    file: UploadFile = File(...),
    ocr: bool = Form(False),
    verbose: bool = Form(False),
):
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")
    
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)
        
    result = convert_pdf_to_markdown(
        path=file_path,
        force_ocr=ocr,
        verbose=verbose,
    )
    
    if result.get("error"):
        raise HTTPException(status_code=500, detail=result["error"])
        
    # 默认保存到临时文件返回
    out_path = os.path.join(UPLOAD_DIR, f"{file.filename}.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(result.get("output", ""))
        
    return FileResponse(out_path, filename=f"{file.filename}.md")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="0.0.0.0")
    args = parser.parse_args()
    
    uvicorn.run(app, host=args.host, port=args.port)
