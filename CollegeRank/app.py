from flask import Flask, render_template, request, jsonify
import json
import math

app = Flask(__name__)


# 加载数据
def load_data():
    with open('college_rank_data.json', 'r', encoding='utf-8') as f:
        return json.load(f)


# 获取筛选选项
@app.route('/api/filters')
def get_filters():
    data = load_data()
    filters = {
        'years': set(),
        'provinces': set(),
        'types': set(),
        'levels': set()
    }

    for year_data in data:
        filters['years'].add(year_data['year'])
        for school in year_data['data']:
            filters['provinces'].add(school['省市'])
            filters['types'].add(school['类型'])
            filters['levels'].add(school['级别'])

    # 转换为列表并排序
    return jsonify({
        'years': sorted(filters['years'], reverse=True),
        'provinces': sorted(filters['provinces']),
        'types': sorted(filters['types']),
        'levels': sorted(filters['levels'])
    })


# 查询接口（添加分页参数）
@app.route('/api/search')
def search():
    data = load_data()
    query = {
        'year': request.args.get('year'),
        'name': request.args.get('name'),
        'province': request.args.get('province'),
        'type': request.args.get('type'),
        'level': request.args.get('level'),
        'page': int(request.args.get('page', 1)),
        'per_page': int(request.args.get('per_page', 10))
    }

    results = []
    for year_data in data:
        if query['year'] and str(year_data['year']) != query['year']:
            continue

        for school in year_data['data']:
            if (query['name'] and query['name'].lower() not in school['学校名称'].lower()):
                continue
            if (query['province'] and school['省市'] != query['province']):
                continue
            if (query['type'] and school['类型'] != query['type']):
                continue
            if (query['level'] and school['级别'] != query['level']):
                continue

            result = school.copy()
            result['year'] = year_data['year']
            results.append(result)

    # 计算分页
    total = len(results)
    total_pages = math.ceil(total / query['per_page'])
    start = (query['page'] - 1) * query['per_page']
    end = start + query['per_page']
    paginated_results = results[start:end]

    return jsonify({
        'data': paginated_results,
        'total': total,
        'page': query['page'],
        'per_page': query['per_page'],
        'total_pages': total_pages
    })


@app.route('/')
def index():
    return render_template('index.html')


if __name__ == '__main__':
    app.run(debug=True)