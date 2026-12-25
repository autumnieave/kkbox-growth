"""Qwen candidate extraction only. No tool execution, file uploads or report generation."""
import json
from pathlib import Path

REV = 'a09a35458c702b33eeacc393d103063234e8bc28'
MODEL = 'Qwen/Qwen2.5-7B-Instruct'


def load_model():
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV)
    cfg = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_compute_dtype=torch.float16)
    net = AutoModelForCausalLM.from_pretrained(MODEL, revision=REV, torch_dtype=torch.float16,
                                              quantization_config=cfg, device_map={'': 0}).eval()

    @torch.inference_mode()
    def choose(question, options):
        letters = 'ABCDEFGHIJK'[:len(options)]
        assert len(options) == len(letters)
        prompt = question + '\n' + '；'.join(f'{k}：{v}' for k,v in zip(letters,options.values())) + '。只回答选项字母。'
        text = tok.apply_chat_template([dict(role='user', content=prompt)], tokenize=False, add_generation_prompt=True)
        inputs = tok(text, return_tensors='pt', add_special_tokens=False).to('cuda')
        ids = [tok.encode(k, add_special_tokens=False) for k in letters]
        assert all(len(v) == 1 for v in ids)
        logits = net(**inputs).logits[0,-1,[v[0] for v in ids]].float()
        assert torch.isfinite(logits).all()
        return dict(code=list(options)[int(logits.argmax())], scores=logits.tolist(), keys=list(options))
    return choose


def extract(q, choose, full=False):
    result, trace = [], []
    for fragment, known in zip(q['parts'],q['base'],strict=True):
        if known and not full:
            result.append(known)
            trace.append([])
            continue
        text = f"只理解业务原话，不猜实际数字。原话：{q['claim']}。只看其中的「{fragment}」。"
        m = choose(text+'谈的是哪个指标？', {**q['metrics'],'X':'外因、干预收益、重训效果、未来保证','?':'无对应指标或无法确定'})
        op, calls = '', [m]
        if m['code'] not in ('X','?'):
            d = choose(text+'对比期相对基准期的方向是什么？',
                       {'<':'严格变少或降低','>':'严格变多或提高','=':'保持不变','>=':'未减少，允许持平或增加','<=':'未增加，允许持平或减少','?':'方向不明'})
            op = d['code']
            calls.append(d)
        trace.append(calls)
        result.append([m['code'],op])
    return dict(request=q, pairs=result, trace=trace, model=MODEL, revision=REV)


def direct(claim, facts, metrics, choose):
    visible = '；'.join(f'{metrics[k]}：{a} → {b}' for k,(a,b) in facts.items())
    return choose(f'核验会员业务判断：{claim}。同口径资料（基准→对比）：{visible or "无"}。只依据资料，任一条件明确矛盾则反驳，所有条件成立才支持，否则证据不足。',
                  {'S':'支持','R':'反驳','U':'证据不足'})


def run(requests, folder):
    choose = load_model()
    for i, q in enumerate(requests):
        answer = extract(q, choose)
        # Return only the proposed conditions, not scores or an invented conclusion.
        answer.pop('trace')
        (folder/f'candidate-{i+1}.json').write_text(json.dumps(answer,ensure_ascii=False),encoding='utf8')


if __name__ == '__main__':
    import sys
    if len(sys.argv)<2:
        raise SystemExit('python qwen_batch.py request.json [more.json ...]')
    run([json.loads(Path(p).read_text('utf8')) for p in sys.argv[1:]],Path.cwd())
