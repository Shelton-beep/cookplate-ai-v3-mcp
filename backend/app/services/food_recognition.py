import logging
import base64, io
from fastapi import UploadFile, File, HTTPException
from PIL import Image, ImageOps
from langchain_core.messages import HumanMessage
from app.schemas.inventory import Scan
from app.services.provider import model
from app.prompts.food_scan import FOOD_SCAN
async def scan(files: list[UploadFile]=File(...)):
    if not 1<=len(files)<=6: raise HTTPException(400,'Upload 1–6 images.')
    content=[{'type':'text','text':FOOD_SCAN}]
    for file in files:
        raw=await file.read(8*1024*1024+1)
        if len(raw)>8*1024*1024: raise HTTPException(413,'Each image must be under 8 MB.')
        try:
            with Image.open(io.BytesIO(raw)) as im:
                if im.width*im.height>30_000_000: raise ValueError('Too large')
                im=ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((1600,1600)); buf=io.BytesIO(); im.save(buf,format='JPEG')
        except Exception: raise HTTPException(400,'Invalid or oversized image.')
        content.append({'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()}})
    chain=model(Scan)
    try: return await chain.ainvoke([HumanMessage(content=content)])
    except Exception as exc:
        logging.getLogger(__name__).warning('Scan failed: %s', type(exc).__name__)
        raise HTTPException(502,'Try another photo or enter foods manually.') from exc
