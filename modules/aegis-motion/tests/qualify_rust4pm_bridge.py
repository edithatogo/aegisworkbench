"""Opt-in native known answers for the explicitly selected Rust4PM bridge."""
import argparse
import copy
from datetime import datetime
from decimal import Decimal
import gzip
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/"tests")]
import motion
from test_conformance import A, B, P1, P2, P3, document, model


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def pipe(exe, args, data, accepted=True):
    result = subprocess.run([str(exe),*args],input=data,capture_output=True,timeout=30,check=False)
    require(result.returncode == (0 if accepted else 1), 'unexpected_bridge_result')
    if not accepted: require(not result.stdout, 'rejected_bridge_output_not_empty')
    return result.stdout


def instant(text):
    return datetime.fromisoformat(text.replace('Z','+00:00')).timestamp()


def xes_content(raw):
    root = ET.fromstring(raw)
    def name(node): return node.tag.rsplit('}',1)[-1]
    def attrs(node):
        result = []
        for child in node:
            tag = name(child)
            if tag not in {'string','date','int','float','boolean','id'}: continue
            value = child.attrib['value']
            if tag == 'date': value = instant(value)
            elif tag == 'int': value = int(value)
            elif tag == 'float': value = float(value)
            elif tag == 'boolean':
                require(value in ('true','false','1','0'), 'invalid_xes_boolean')
                value = value in ('true','1')
            result.append((tag,child.attrib['key'],value))
        return sorted(result)
    traces = []
    for trace in (n for n in root if name(n) == 'trace'):
        traces.append((attrs(trace),[attrs(n) for n in trace if name(n) == 'event']))
    extensions = sorted((n.attrib['name'],n.attrib['prefix'],n.attrib['uri']) for n in root if name(n) == 'extension')
    classifiers = sorted((n.attrib['name'],n.attrib['keys'],n.get('scope','event')) for n in root if name(n) == 'classifier')
    defaults = sorted((n.attrib['scope'],attrs(n)) for n in root if name(n)=='global')
    return extensions, classifiers, attrs(root), defaults, traces


def check_numeric_import(exe):
    # Keep original number tokens, including precision that json.loads would round.
    rejected = ('9007199254740993', '"-9007199254740993"', '9007199254740993.0',
                '"90071992547409930e-1"', '9223372036854775807', '18446744073709551615',
                '1e-400', '"-1e-400"', '0.99999999999999999')
    accepted = [('5', 5), ('"5.0"', 5), ('1.25', 1.25), ('"-.125"', -0.125),
                ('9007199254740991.0', 2**53-1), ('9007199254740992', 2**53), ('9007199254740994', 2**53+2),
                ('"-90071992547409920e-1"', -(2**53)), ('0e-400', 0),
                ('4611686018427387904', 2**62), ('9223372036854775808', 2**63),
                ('\"-18446744073709551616\"', -(2**64))]
    for kind in ('events','objects'):
        log = typed_ocel()
        if kind == 'objects':
            log['objectTypes'][0]['attributes'][0]['type'] = 'float'
        index = 2 if kind == 'events' else 0
        log[kind][0]['attributes'][index]['value'] = 'raw_number'
        template = motion.encoded(log)
        def encoded(token):
            return template.replace(b'"raw_number"', token.encode('ascii'))
        for token in rejected:
            for dest in ('json','xml','sqlite'):
                pipe(exe,['roundtrip-ocel','json',dest],encoded(token),accepted=False)
        for token, expected in accepted:
            result = pipe(exe,['roundtrip-ocel','json','json'],encoded(token))
            # Parsing as binary64 can conceal an export rounded to a different integer.
            for output in (result, pipe(exe,['roundtrip-ocel','json','json'],result)):
                value = json.loads(output,parse_float=Decimal)[kind][0]['attributes'][index]['value']
                require(type(value) is Decimal and value == expected, 'numeric_attribute_changed')
    return {'refusals':6*len(rejected),'accepted':2*len(accepted)}


def check_import_refusals(exe, xes):
    # A successful second import cannot recover data lost on the first.
    invalid = [('int','missing'), ('boolean','damaged'), ('float','unknown'),
               ('date','later'), ('id','invalid'), ('custom','unsupported')]
    for tag, value in invalid:
        root = ET.fromstring(xes)
        ET.SubElement(root.find('.//event'),tag,{'key':'fixture:invalid','value':value})
        raw = ET.tostring(root,encoding='utf-8',xml_declaration=True)
        for src, data in (('xes',raw),('xes.gz',gzip.compress(raw))):
            for dst in ('xes','xes.gz'):
                pipe(exe,['roundtrip-xes',src,dst],data,accepted=False)

    source = motion.encoded(typed_ocel())
    xml = ET.fromstring(pipe(exe,['roundtrip-ocel','json','xml'],source))
    xml.find('./objects/object/attributes/attribute').set('time','invalid')
    # Use equivalent escaped keys as well as repeated literal ones.
    duplicate = [(b'"eventTypes":',b'"eventTypes":[],'), (b'"objects":',b'"objects":[],'),
                 (b'"id":',br'"\u0069d":"c1",'), (b'"value":',b'"value":123,'),
                 (b'"objectId":',br'"object\u0049d":"other",')]
    for dst in ('json','xml','sqlite'):
        pipe(exe,['roundtrip-ocel','xml',dst],ET.tostring(xml),accepted=False)
        for key, repeated in duplicate:
            require(key in source, 'duplicate_case_missing_field')
            pipe(exe,['roundtrip-ocel','json',dst],source.replace(key,repeated+key,1),accepted=False)
    return {'xes':4*len(invalid),'ocel_xml':3,'ocel_duplicate_keys':3*len(duplicate)}


def check_lexical_values(exe, xes):
    # The provider may already have rounded the value when we see its typed log.
    wrong_time = '2026-12-01T09:30:00.9876543219Z'
    valid_time = '2026-12-01T09:30:00.987654321Z'
    bad_floats = ['9007199254740993', '1e-400', 'INF', '-inf']
    source = typed_ocel()
    raw = motion.encoded(source)
    def convert(src, dst, data):
        return pipe(exe,['roundtrip-ocel',src,dst],data)
    xml = ET.fromstring(convert('json','xml',raw))
    rejected = []
    for key in ('events','objects'):
        row = source[key][0]
        for target in ([row, row['attributes'][4]] if key == 'events' else [row['attributes'][0]]):
            field = 'time' if 'time' in target else 'value'
            original = target[field]
            target[field] = wrong_time
            rejected.append(('json',motion.encoded(source)))
            target[field] = original
    for xpath in ('./events/event','./objects/object/attributes/attribute'):
        damaged = copy.deepcopy(xml)
        damaged.find(xpath).set('time',wrong_time)
        rejected.append(('xml',ET.tostring(damaged)))
    for name, values in [('rate',bad_floats),('when',[wrong_time])]:
        for value in values:
            damaged = copy.deepcopy(xml)
            damaged.find(f'./events/event/attributes/attribute[@name="{name}"]').text = value
            rejected.append(('xml',ET.tostring(damaged)))
    for path in ('.','./events/event','./objects/object/attributes'):
        damaged = copy.deepcopy(xml)
        ET.SubElement(damaged.find(path),'unsupported')
        rejected.append(('xml',ET.tostring(damaged)))
    damaged = copy.deepcopy(xml)
    damaged.find('./events/event').set('review_note','lost')
    rejected.append(('xml',ET.tostring(damaged)))
    for fmt, data in rejected:
        for dst in ('json','xml','sqlite'):
            pipe(exe,['roundtrip-ocel',fmt,dst],data,accepted=False)
    # Shortest-float XML output can itself be lossy even with an exact input.
    pipe(exe,['roundtrip-ocel','json','xml'],raw.replace(b'1.25',b'9223372036854775808'),accepted=False)

    source['events'][0]['time'] = valid_time
    source['events'][0]['attributes'][0]['value'] = wrong_time  # Plain text
    source['events'][0]['attributes'][2]['value'] = 9007199254740994.0
    typed = convert('json','xml',motion.encoded(source))
    again = json.loads(convert('xml','json',typed),parse_float=Decimal)
    event = again['events'][0]
    require(event['time']==valid_time and event['attributes'][0]['value']==wrong_time
            and event['attributes'][2]['value']==9007199254740994, 'xml_precision_control')

    cases = [('float',v) for v in bad_floats]+[('date',wrong_time),('date',wrong_time.replace('.',':'))]
    for tag, value in cases:
        root = ET.fromstring(xes)
        ET.SubElement(root.find('.//event'),tag,{'key':'fixture:test','value':value})
        data = ET.tostring(root)
        for src, body in [('xes',data),('xes.gz',gzip.compress(data))]:
            for dst in ('xes','xes.gz'):
                pipe(exe,['roundtrip-xes',src,dst],body,accepted=False)
    for edit in ('scope','extra'):
        root = ET.fromstring(xes)
        if edit=='scope':
            root.find('classifier').set('scope','trace')
        else:
            root.find('extension').set('extra','unrepresented')
        pipe(exe,['roundtrip-xes','xes','xes'],ET.tostring(root),accepted=False)
    return {'ocel':len(rejected)*3+1,'xes':4*len(cases)+2,'xml_control':True}


def check_xml_structure(exe, xes):
    # A missing value is not the same as an explicitly empty string.
    source = ET.fromstring(xes)
    cases = []
    for tag, field in [('string','key'),('string','value'),('date','value'),
                       ('extension','uri'),('classifier','keys')]:
        root = copy.deepcopy(source)
        del root.find('.//'+tag).attrib[field]
        cases.append(ET.tostring(root))
    root = copy.deepcopy(source)
    root.append(copy.deepcopy(root.find('.//event')))
    cases.append(ET.tostring(root))
    for data in cases:
        for fmt, body in [('xes',data),('xes.gz',gzip.compress(data))]:
            pipe(exe,['roundtrip-xes',fmt,'xes'],body,accepted=False)
    first = source.find('.//event')
    ET.SubElement(first,'string',{'key':'empty','value':''})
    encoded=pipe(exe,['roundtrip-xes','xes','xes.gz'],ET.tostring(source))
    require(xes_content(gzip.decompress(encoded))==xes_content(ET.tostring(source)),'empty_xes_value')

    xml = ET.fromstring(pipe(exe,['roundtrip-ocel','json','xml'],motion.encoded(typed_ocel())))
    invalid = []
    for path, key, value in [
            ('.//relationship','object-id',None),
            ('./events/event/attributes/attribute','time','2026-12-01T09:30:00Z'),
            ('./object-types/object-type/attributes/attribute','time','2026-12-01T09:00:00Z'),
            ('./objects/object/attributes/attribute','type','string')]:
        root = copy.deepcopy(xml)
        if value is None:
            del root.find(path).attrib[key]
        else:
            root.find(path).set(key,value)
        invalid.append(ET.tostring(root))
    for tag in ('relationship','attribute','event-type'):
        root = copy.deepcopy(xml)
        root.append(copy.deepcopy(root.find('.//'+tag)))
        invalid.append(ET.tostring(root))
    for tag in ('event-type','object-type'):
        root = copy.deepcopy(xml)
        root.find(tag+'s').append(copy.deepcopy(root.find('.//'+tag)))
        invalid.append(ET.tostring(root))
    # Enforce the same limit for expanded gzip logs, including concatenated members.
    expanded = gzip.compress(b'<log>') + gzip.compress(b' ' * motion.LIMIT + b'</log>')
    pipe(exe,['roundtrip-xes','xes.gz','xes'],expanded,accepted=False)
    pipe(exe,['roundtrip-xes','xes.gz','xes'],encoded[:-2],accepted=False)
    for data in invalid:
        for dst in ('json','xml','sqlite'):
            pipe(exe,['roundtrip-ocel','xml',dst],data,accepted=False)
    return {'xes':len(cases)*2+2,'ocel':len(invalid)*3,'empty_string':True}


def check_xml_headers_and_defaults(exe):
    # Rust4PM emits the metadata when it reads the first trace.
    header = [b'<string key="study" value="pilot"/>',
              b'<extension name="Study" prefix="study" uri="https://example.org/study"/>',
              b'<classifier name="Phase" keys="study:phase"/>',
              b'<global scope="trace"><string key="study:phase" value="trial"/></global>']
    for field in header:
        early = b'<log>'+field+b'<trace/></log>'
        actual = pipe(exe,['roundtrip-xes','xes','xes'],early)
        require(xes_content(actual)==xes_content(early),'early_xes_header')
        late = b'<log><trace/>'+field+b'<trace/></log>'
        for fmt, body in [('xes',late),('xes.gz',gzip.compress(late))]:
            for dst in ('xes','xes.gz'):
                pipe(exe,['roundtrip-xes',fmt,dst],body,accepted=False)

    source = typed_ocel()
    xml = ET.fromstring(pipe(exe,['roundtrip-ocel','json','xml'],motion.encoded(source)))
    del xml.find('./objects/object/objects/relationship').attrib['qualifier']
    del xml.find('./object-types/object-type/attributes/attribute').attrib['type']
    del xml.find('./objects/object/attributes/attribute').attrib['time']
    source['objects'][0]['relationships'][0]['qualifier'] = ''
    source['objects'][0]['attributes'][0]['time'] = '1970-01-01T00:00:00Z'
    for dst in ('json','xml','sqlite'):
        result = pipe(exe,['roundtrip-ocel','xml',dst],ET.tostring(xml))
        returned = pipe(exe,['roundtrip-ocel',dst,'json'],result)
        require(ocel_content(json.loads(returned))==ocel_content(source),'ocel_xml_defaults')
    return {'late_refused':4*len(header),'early_preserved':len(header),'defaults':3}


def check_sqlite_import(exe):
    source=typed_ocel()
    data=pipe(exe,['roundtrip-ocel','json','sqlite'],motion.encoded(source))
    # Freeze complete SQLite files. Serializing an uncommitted transaction can
    # accidentally test the original bytes.
    def changed(sql):
        with sqlite3.connect(':memory:') as db:
            db.deserialize(data)
            db.execute(sql)
            db.commit()
            result=db.serialize()
        db.close()
        require(result!=data,'sqlite_fixture_unchanged')
        return result

    mutations = [
        "CREATE TABLE notes AS SELECT 'unrepresented' AS note",
        "ALTER TABLE event ADD COLUMN extra TEXT DEFAULT 'unrepresented'",
        "UPDATE event_step SET ocel_time='2026-12-01T09:30:00.9876543219Z' WHERE ocel_id='e1'",
        "UPDATE event_step SET ok=3 WHERE ok=1",
        "UPDATE event_step SET count=3.14 WHERE count=7",
        "DELETE FROM event_step WHERE ocel_id='e1'",
    ]
    for sql in mutations:
        raw=changed(sql)
        for dst in ('json','xml','sqlite'):
            pipe(exe,['roundtrip-ocel','sqlite',dst],raw,accepted=False)
    # Physical row order and indexing do not define OCEL event order.
    raw=changed("CREATE INDEX review_order ON event_step(ocel_time DESC)")
    back=pipe(exe,['roundtrip-ocel','sqlite','json'],raw)
    require(ocel_content(json.loads(back))==ocel_content(source),'sqlite_indexed_control')
    raw=changed("ALTER TABLE event_step ADD COLUMN extra TEXT DEFAULT 'new'")
    log=json.loads(pipe(exe,['roundtrip-ocel','sqlite','json'],raw))
    require({'name':'extra','type':'string'} in log['eventTypes'][0]['attributes']
            and all({'name':'extra','value':'new'} in e['attributes'] for e in log['events']),
            'sqlite_typed_column')
    return {'refused':3*len(mutations),'indexed':True,'typed_column':True}


def typed_ocel():
    definitions = [{'name':'text','type':'string'},{'name':'count','type':'integer'},
                   {'name':'rate','type':'float'},{'name':'ok','type':'boolean'},
                   {'name':'when','type':'time'}]
    values = ['Résumé & <item>',7,1.25,True,'2026-12-01T09:30:00Z']
    return {'eventTypes':[{'name':'step','attributes':definitions}],
            'objectTypes':[{'name':'case','attributes':[{'name':'state','type':'string'}]},
                           {'name':'document','attributes':[]}],
            'objects':[{'id':'c1','type':'case','attributes':[{'name':'state','value':'ready','time':'2026-12-01T09:00:00Z'}],
                        'relationships':[{'objectId':'d1','qualifier':'contains'}]},
                       {'id':'d1','type':'document','attributes':[],'relationships':[]}],
            'events':[{'id':'e1','type':'step','time':'2026-12-01T09:30:00Z',
                       'attributes':[{'name':a['name'],'value':v} for a,v in zip(definitions,values)],
                       'relationships':[{'objectId':'c1','qualifier':'case'},{'objectId':'d1','qualifier':'input'}]},
                      {'id':'e2','type':'step','time':'2026-12-01T09:35:00Z','attributes':[],
                       'relationships':[{'objectId':'d1','qualifier':'output'}]}]}


def ocel_content(doc):
    def declarations(rows):
        return {row['name']:{attr['name']:attr['type'] for attr in row['attributes']} for row in rows}
    event_types, object_types = declarations(doc['eventTypes']), declarations(doc['objectTypes'])
    def value(v, typ):
        if typ == 'time': return ('time',instant(v))
        return (type(v).__name__,v)
    def links(row): return sorted((x['objectId'],x['qualifier']) for x in row['relationships'])
    events = sorted((e['id'],e['type'],instant(e['time']),
                     sorted((a['name'],value(a['value'],event_types[e['type']][a['name']])) for a in e['attributes']),links(e)) for e in doc['events'])
    objects = sorted((o['id'],o['type'],sorted((a['name'],instant(a['time']),value(a['value'],object_types[o['type']][a['name']])) for a in o['attributes']),links(o)) for o in doc['objects'])
    return event_types,object_types,events,objects


def check_roundtrip_cli(root, exe, expected_hash, xes):
    source = typed_ocel()
    raw = motion.encoded(source)
    xes_files = {'xes':xes, 'xes.gz':gzip.compress(xes)}
    ocel_files = {'ocel.json':raw}
    for dst in ('xml','sqlite'):
        ocel_files['ocel.'+dst] = pipe(exe,['roundtrip-ocel','json',dst],raw)
    selected = root/'selected log'
    count = 0
    for family in (xes_files, ocel_files):
        for src, body in family.items():
            selected.write_bytes(body)
            for dst in family:
                run = f'convert-{count}'
                command = [sys.executable,'-I','-B',str(ROOT/'motion.py'),'rust4pm-roundtrip',
                           str(selected),'--input-sha256',motion.digest(body),'--from-format',src,
                           '--to-format',dst,'--executable',str(exe),'--sha256',expected_hash,
                           '--data-root',str(root),'--run-id',run]
                result = subprocess.run(command,capture_output=True,timeout=45,check=False)
                require(result.returncode==0 and selected.read_bytes()==body,'conversion_cli_failed')
                receipt = json.loads(result.stdout)
                directory = root/'motion'/run
                name = 'events.'+dst
                output = (directory/name).read_bytes()
                record = (directory/'roundtrip.json').read_bytes()
                require(receipt['sha256']=={name:motion.digest(output),'roundtrip.json':motion.digest(record)}
                        and json.loads(record)=={'schema_version':'aegis-motion-roundtrip/1',
                        'provider':'rust4pm','executable_sha256':expected_hash,
                        'input_format':src,'output_format':dst,'input_sha256':motion.digest(body),
                        'output_sha256':motion.digest(output),'output_file':name},'conversion_receipt')
                if dst in xes_files:
                    plain = output if dst=='xes' else gzip.decompress(output)
                    require(xes_content(plain)==xes_content(xes),'conversion_xes_mismatch')
                else:
                    decoded = pipe(exe,['roundtrip-ocel',dst.removeprefix('ocel.'),'json'],output)
                    require(ocel_content(json.loads(decoded))==ocel_content(source),'conversion_ocel_mismatch')
                count += 1
    return count


def qualify(executable, expected_hash):
    exe = motion.trusted_executable(executable,expected_hash)
    with tempfile.TemporaryDirectory(prefix='motion-rust4pm-native-') as directory:
        root = Path(directory).resolve()
        revision = motion.record(root,'study','none',document())['revision']
        reference = root/'reference.json'
        reference.write_bytes(motion.encoded({'schema_version':'aegis-motion-petri-reference/1','reviewer':'alice',
            'cases':['match','missing','deviate','tied','open','unknown'],'model':model()}))
        result = motion.rust4pm_conformance(root,'study',revision,reference,motion.digest(reference.read_bytes()),str(exe),expected_hash)
        rows = {row['case']:row for row in result['cases']}
        require([rows[k]['alignment']['cost'] for k in ('match','missing','deviate')] == [0,1,2], 'alignment_known_answers')
        require(all(rows[k]['status'] == 'not_assessable' for k in ('tied','open','unknown')), 'alignment_censoring')
        require(result['model_coverage'] == {
            'aligned_cases':3,'not_assessable_cases':3,'zero_cost_cases':1,'log_moves':1,
            'final_marking_matches':[3],
            'transitions':{A:{'synchronous':3,'model_only':0},B:{'synchronous':1,'model_only':2}}},
            'alignment_coverage')
        command = subprocess.run([sys.executable,'-B',str(ROOT/'motion.py'),'rust4pm-conformance','study',
            '--expect-revision',revision,'--reference',str(reference),'--reference-sha256',motion.digest(reference.read_bytes()),
            '--executable',str(exe),'--sha256',expected_hash,'--data-root',str(root),'--run-id','alignment'],
            capture_output=True,timeout=30,check=False)
        require(command.returncode == 0,'alignment_cli_failed')
        cli = json.loads((root/'motion'/'alignment'/'conformance.json').read_bytes())
        require(cli == result,'alignment_cli_mismatch')

        alternate = model()
        alternate['final_markings'].append({P2:1})
        request = {'model':alternate, 'traces':[{'case':'short','activities':['A']}]}
        aligned = json.loads(pipe(exe,['align'],motion.encoded(request)))
        short = aligned['cases'][0]['result']
        motion.check_alignment(short,['A'],motion.petri_reference(alternate))
        require(short['cost'] == 0 and aligned['max_states'] == 100000,'alternate_final_marking')
        alternate['final_markings'].append({'missing':1})
        pipe(exe,['align'],motion.encoded(request),accepted=False)

        for counts in ((2,1),(1,2),(2,3)):
            net = model()
            final = next(iter(net['final_markings'][0]))
            net['final_markings'] = [{final:n} for n in counts]
            request = {'model':net, 'traces':[{'case':'match','activities':['A','B']}]}
            case = json.loads(pipe(exe,['align'],motion.encoded(request)))['cases'][0]
            if 1 in counts:
                require(case['error'] is None and case['result']['cost']==0,'reachable_final_skipped')
                motion.check_alignment(case['result'],['A','B'],motion.petri_reference(net))
            else:
                require(case['result'] is None and case['error'],'unreachable_final_aligned')

        # The unreachable ending sorts first. A one-move deviation also
        # prevents a zero-cost short circuit from masking search failures.
        for markings in ([{P1:2},{P3:1}], [{P3:1},{P1:2}]):
            net = model()
            net['final_markings'] = markings
            request = {'model':net,'traces':[{'case':'short','activities':['A']}]}
            case = json.loads(pipe(exe,['align'],motion.encoded(request)))['cases'][0]
            require(case['error'] is None and case['result']['cost']==1,'unreachable_before_deviation')
            motion.check_alignment(case['result'],['A'],motion.petri_reference(net))

        source = document()
        for event in source['events']:
            if event['case'] == 'match': event['label'] = 'Résumé & <step>'
        source['events'][0]['attributes'] = {
            'count':{'type':'integer','value':0}, 'reviewed':{'type':'boolean','value':False},
            'ratio':{'type':'float','value':1.25}, 'phase':{'type':'string','value':'Résumé & <stage>'},
            'due':{'type':'time','value':'2026-12-15T08:00:00.123456Z'}}
        edges = [{'objectId':'batch:b1','qualifier':q} for q in ('part-of','billed-to')]
        source['events'][0]['objects'] = [{'type':'request','id':'r1','qualifier':'input','relationships':edges,
            'attributes':copy.deepcopy(source['events'][0]['attributes'])}]
        source['events'][-1]['objects'] = [{'type':'request','id':'r1','qualifier':'output',
            'attributes':{'count':{'type':'integer','value':2}}}]
        source['events'][-1]['objects'].append({'type':'batch','id':'b1','qualifier':'input'})
        events,_ = motion.prepare(source)
        exported,xes = motion.exports(events)
        obj, = [o for o in exported['objects'] if o['id']=='request:r1']
        require(obj['relationships']==edges, 'motion_object_relationships')
        require(len(obj['attributes'])==6 and
                [(a['time'],a['value']) for a in obj['attributes'] if a['name']=='detail_count'] ==
                [(events[0]['at'],0),(events[-1]['at'],2)], 'motion_object_history')
        projected = [json.loads(n.attrib['value']) for n in ET.fromstring(xes).iter('string')
                     if n.get('key')=='aegis:objects']
        require(projected == [events[0]['objects'],events[-1]['objects']], 'motion_xes_object_history')
        require(len([a for a in exported['events'][0]['attributes'] if a['name'].startswith('detail_')]) == 5,
                'missing_motion_attributes')
        for codec in ('xml','sqlite'):
            raw = pipe(exe,['roundtrip-ocel','json',codec],motion.encoded(exported))
            restored = json.loads(pipe(exe,['roundtrip-ocel',codec,'json'],raw))
            require(ocel_content(exported)==ocel_content(restored),'motion_ocel_'+codec+'_mismatch')
        xroot = ET.fromstring(xes)
        event = xroot.find('.//event')
        for tag,key,val in [('int','fixture:count','7'),('float','fixture:rate','1.25'),('boolean','fixture:ok','true')]:
            ET.SubElement(event,tag,{'key':key,'value':val})
        xes = ET.tostring(xroot,encoding='utf-8',xml_declaration=True)
        zipped = pipe(exe,['roundtrip-xes','xes','xes.gz'],xes)
        returned = pipe(exe,['roundtrip-xes','xes.gz','xes'],zipped)
        require(xes_content(xes) == xes_content(returned),'xes_semantic_mismatch')
        damaged = ET.fromstring(xes)
        damaged.find('.//boolean').set('value','damaged')
        try:
            xes_content(ET.tostring(damaged))
        except ValueError as error:
            require(str(error)=='invalid_xes_boolean','unexpected_xes_failure')
        else:
            raise ValueError('accepted_invalid_xes_boolean')

        for tag in ('extension','classifier'):
            reduced = ET.fromstring(xes)
            reduced.remove(reduced.find(tag))
            require(xes_content(xes)!=xes_content(ET.tostring(reduced)), 'missing_xes_declaration_ignored')
        xroot.find('classifier').set('scope','trace')
        require(xes_content(xes)!=xes_content(ET.tostring(xroot)), 'changed_classifier_scope_ignored')

        source = typed_ocel()
        # The first import must not silently discard extension fields.
        paths = [(), ('eventTypes',0), ('objectTypes',0), ('eventTypes',0,'attributes',0),
                 ('objectTypes',0,'attributes',0), ('events',1), ('events',0,'attributes',1),
                 ('events',1,'relationships',0), ('objects',1), ('objects',0,'attributes',0),
                 ('objects',0,'relationships',0)]
        for path in paths:
            extra = copy.deepcopy(source)
            row = extra
            for key in path:
                row = row[key]
            row['review_note'] = 'fictional'
            for dest in ('json','xml','sqlite'):
                pipe(exe,['roundtrip-ocel','json',dest],motion.encoded(extra),accepted=False)
        # Omitted default collections are legal. Exercise JSON input and output too.
        sparse = {'eventTypes':[{'name':'step'}], 'objectTypes':[]}
        restored = json.loads(pipe(exe,['roundtrip-ocel','json','json'],motion.encoded(sparse)))
        require(restored['eventTypes'][0]['name']=='step' and not restored.get('events'),
                'ocel_defaults_changed')
        xml = pipe(exe,['roundtrip-ocel','json','xml'],motion.encoded(source))
        returned = json.loads(pipe(exe,['roundtrip-ocel','xml','json'],xml))
        require(ocel_content(source) == ocel_content(returned),'ocel_semantic_mismatch')
        via_sqlite = pipe(exe,['roundtrip-ocel','xml','sqlite'],xml)
        via_xml = pipe(exe,['roundtrip-ocel','sqlite','xml'],via_sqlite)
        combined = json.loads(pipe(exe,['roundtrip-ocel','xml','json'],via_xml))
        require(ocel_content(source) == ocel_content(combined),'mixed_ocel_semantic_mismatch')
        sqlite_source = copy.deepcopy(source)
        sqlite_source['eventTypes'][0]['attributes'] = [a for a in sqlite_source['eventTypes'][0]['attributes'] if a['name'] != 'ok']
        for event in sqlite_source['events']:
            event['attributes'] = [a for a in event['attributes'] if a['name'] != 'ok']
        sqlite_bytes = pipe(exe,['roundtrip-ocel','json','sqlite'],motion.encoded(sqlite_source))
        with sqlite3.connect(':memory:') as db:
            db.deserialize(sqlite_bytes)
            require([db.execute('SELECT COUNT(*) FROM "'+name+'"').fetchone()[0] for name in
                     ('event','object','event_object','object_object')] == [2,2,3,1],'sqlite_identity_or_link_mismatch')
        sqlite_returned = json.loads(pipe(exe,['roundtrip-ocel','sqlite','json'],sqlite_bytes))
        require(ocel_content(sqlite_source) == ocel_content(sqlite_returned),'sqlite_semantic_mismatch')
        for value in (True, False):
            boolean = copy.deepcopy(source)
            boolean['events'][0]['attributes'][3]['value'] = value
            raw = pipe(exe,['roundtrip-ocel','json','sqlite'],motion.encoded(boolean))
            with sqlite3.connect(':memory:') as db:
                db.deserialize(raw)
                require(db.execute('SELECT ok FROM event_step ORDER BY ocel_id').fetchall()
                        == [(int(value),),(None,)],'sqlite_boolean_or_absence_mismatch')
            returned = json.loads(pipe(exe,['roundtrip-ocel','sqlite','json'],raw))
            require(ocel_content(boolean) == ocel_content(returned),'sqlite_boolean_mismatch')
        missing = copy.deepcopy(source); missing['events'][0]['relationships'][0]['objectId'] = 'missing'
        pipe(exe,['roundtrip-ocel','json','xml'],motion.encoded(missing),accepted=False)
        empty = copy.deepcopy(source); empty['eventTypes'][0]['attributes'].append({'name':'empty','type':'string'})
        empty['events'][0]['attributes'].append({'name':'empty','value':''})
        raw = pipe(exe,['roundtrip-ocel','json','xml'],motion.encoded(empty))
        returned = json.loads(pipe(exe,['roundtrip-ocel','xml','json'],raw))
        require(ocel_content(empty) == ocel_content(returned),'xml_empty_string_mismatch')
        empty['events'][0]['attributes'][-1]['value'] = None
        pipe(exe,['roundtrip-ocel','json','xml'],motion.encoded(empty),accepted=False)
        return {'scope':'fictional native behavior on selected executable only; not a standards certificate',
                'executable_sha256':expected_hash,'alignment_costs':[0,1,2],
                'model_coverage':result['model_coverage'],
                'missing_censored_tied_held':True,'cli_result_matches':True,
                'xes':'multi-case scalar attributes, Unicode, xes.gz and lifecycle',
                'ocel':'typed JSON/XML, qualified event-object and object-object links',
                'ocel_sqlite':'selected string, integer, float, boolean and time attributes and qualified links',
                'motion_object_history':True, 'motion_object_relationships':True,
                'motion_typed_event_attributes':['boolean','integer','float','string','time'],
                'numeric_import':check_numeric_import(exe),
                'import_refusals':check_import_refusals(exe,xes),
                'lexical_refusals':check_lexical_values(exe,xes),
                'structure_refusals':check_xml_structure(exe,xes),
                'sqlite_import':check_sqlite_import(exe),
                'cli_conversions':check_roundtrip_cli(root,exe,expected_hash,xes),
                'xml_headers':check_xml_headers_and_defaults(exe),
                'unknown_ocel_json_fields_refused':len(paths),'ocel_defaults_preserved':True,
                'dangling_link_refused':True,'xml_empty_string_preserved':True,'null_refused':True,
                'sqlite_boolean_and_absence_preserved':True,'alternate_final_marking':True,
                'unreachable_endings_checked':True,'xes_declarations_checked':True,'ocel_xml_sqlite_xml':True,'motion_ocel_xml_and_sqlite':True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--executable',required=True)
    parser.add_argument('--sha256',required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(qualify(args.executable,args.sha256),indent=2))
    except (ValueError,OSError,TypeError,KeyError,subprocess.SubprocessError):
        print(json.dumps({'status':'not_qualified','reason':'native_known_answer_or_provider_unavailable'}),file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__': sys.exit(main())
