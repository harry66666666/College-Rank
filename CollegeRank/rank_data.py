from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import NoSuchElementException, TimeoutException, StaleElementReferenceException
import pandas as pd
import time
import logging
import sys
import json
import os

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

# 全局变量
all_years_data = []
DATA_FILE = 'college_rank_data.json'


def init_driver():
    """初始化浏览器驱动"""
    chrome_options = Options()
    chrome_options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36")
    chrome_options.add_argument("referer=https://www.shanghairanking.cn/")
    chrome_options.add_argument("accept-language=zh-CN,zh;q=0.9")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)

    driver = webdriver.Chrome(options=chrome_options)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": """
        Object.defineProperty(navigator, 'webdriver', {
          get: () => undefined
        })
      """
    })
    return driver


def select_year(driver, year):
    """选择指定年份"""
    try:
        year = str(year)
        year_selector = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.XPATH, '//div[@class="rank-select"]//input[@readonly]'))
        )
        driver.execute_script("arguments[0].click();", year_selector)
        logger.info(f"已点击年份选择器，准备选择{year}年")

        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located(
                (By.XPATH, '//div[@class="rk-tooltip" and not(contains(@style,"display: none"))]'))
        )

        year_option = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.XPATH, f'//div[@class="rk-tooltip"]//*[contains(text(), "{year}")]'))
        )
        driver.execute_script("arguments[0].click();", year_option)
        logger.info(f"已选择{year}年")

        WebDriverWait(driver, 10).until(
            EC.invisibility_of_element_located(
                (By.XPATH, '//div[@class="rk-tooltip" and not(contains(@style,"display: none"))]'))
        )
        time.sleep(3)
        logger.info(f"{year}年数据加载完成")

    except Exception as e:
        logger.error(f"选择年份{year}失败: {str(e)}")
        raise



def get_page_data(driver, global_counter):
    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_all_elements_located((By.XPATH, '//tbody/tr'))
        )

        rows = driver.find_elements(By.XPATH, '//tbody/tr')
        page_data = []

        for i in range(1, len(rows) + 1):
            try:
                row = driver.find_element(By.XPATH, f'//tbody/tr[{i}]')
                driver.execute_script("arguments[0].scrollIntoView();", row)
                time.sleep(0.1)

                rank = row.find_element(By.XPATH, './td[1]/div').text.strip()
                rank = int(rank) if rank.isdigit() else 0

                name = row.find_element(By.XPATH, './td[2]//span').text.strip()
                if ' ' in name and name.split(' ')[0].isdigit():
                    name = ' '.join(name.split(' ')[1:])

                # 新增：爬取校徽图片URL
                try:
                    logo_img = row.find_element(By.XPATH, './/td[2]//img[@class="univ-logo"]')
                    logo_url = logo_img.get_attribute('src')
                    alt_text = logo_img.get_attribute('alt') or name
                except NoSuchElementException:
                    logo_url = ""
                    alt_text = name

                try:
                    level = row.find_element(By.XPATH, './/p[@class="tags"]').text.strip()
                except:
                    level = "普通高校"

                province = row.find_element(By.XPATH, './td[3]').text.strip()
                school_type = row.find_element(By.XPATH, './td[4]').text.strip()
                score = row.find_element(By.XPATH, './td[5]').text.strip()
                level_detail = row.find_element(By.XPATH, './td[6]').text.strip()

                page_data.append({
                    "排名": rank,
                    "学校名称": name,
                    "级别": level,
                    "省市": province,
                    "类型": school_type,
                    "总分": score,
                    "办学层次": level_detail,
                    "校徽URL": logo_url,
                    "校徽描述": alt_text
                })

            except Exception as e:
                logger.warning(f"第{i}行数据提取失败: {str(e)}")
                continue

        logger.info(f"本页获取到 {len(page_data)} 条数据（包含校徽信息）")
        return page_data, 0

    except Exception as e:
        logger.error(f"获取页面数据失败: {str(e)}")
        return [], 0



def click_next_page(driver, wait):
    try:
        first_school = driver.find_element(By.XPATH, '//tbody/tr[1]/td[2]').text
        next_btn = wait.until(
            EC.presence_of_element_located(
                (By.XPATH, '//li[contains(@class, "ant-pagination-next") and not(contains(@class, "disabled"))]')
            )
        )

        driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(1)

        ActionChains(driver).move_to_element(next_btn).pause(0.5).click().perform()

        wait.until(
            lambda d: d.find_element(By.XPATH, '//tbody/tr[1]/td[2]').text != first_school
        )
        time.sleep(2)
        return True

    except TimeoutException:
        logger.info("已到达最后一页，无法继续翻页")
        return False
    except Exception as e:
        logger.error(f"翻页失败: {str(e)}")
        return False


def select_year(driver, year):
    try:
        driver.get(f'https://www.shanghairanking.cn/rankings/bcur/{year}')
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.XPATH, f'//h1[contains(text(), "{year}中国大学排名")]'))
        )
        time.sleep(3)
        return True
    except Exception as e:
        logger.error(f"选择年份{year}失败: {str(e)}")
        return False


def click_next_page(driver, wait):
    try:
        first_school = driver.find_element(By.XPATH, '//tbody/tr[1]/td[2]').text
        next_btn = wait.until(
            EC.element_to_be_clickable(
                (By.XPATH, '//li[contains(@class, "ant-pagination-next") and not(contains(@class, "disabled"))]')
            )
        )

        driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(1)

        ActionChains(driver).move_to_element(next_btn).pause(0.5).click().perform()

        wait.until(
            lambda d: d.find_element(By.XPATH, '//tbody/tr[1]/td[2]').text != first_school
        )
        time.sleep(2)
        return True

    except TimeoutException:
        logger.info("已到达最后一页")
        return False
    except Exception as e:
        logger.error(f"翻页失败: {str(e)}")
        return False


def load_data():
    """加载已存储的数据"""
    if not os.path.exists(DATA_FILE):
        return []
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"加载存储数据失败: {str(e)}")
        return []


def save_data(data):
    try:
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        logger.info(f"数据已保存至 {DATA_FILE}")
    except Exception as e:
        logger.error(f"保存数据失败: {str(e)}")


def year_exists(data, year):
    """检查年份是否已存在"""
    return any(item['year'] == year for item in data)


def main():
    global all_years_data

    try:
        # 加载已有数据
        all_years_data = load_data()
        driver = init_driver()
        years = list(range(2025, 2014, -1))  # 2025到2015年

        for year in years:
            if year_exists(all_years_data, year):
                logger.info(f"{year}年数据已存在，跳过爬取")
                continue

            logger.info(f"\n{'=' * 30} 开始爬取{year}年数据 {'=' * 30}")

            driver.get(f'https://www.shanghairanking.cn/rankings/bcur/{year}')
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.XPATH, f'//h1[contains(text(), "{year}")]'))
            )
            time.sleep(3)

            year_data = {
                "year": year,
                "data": []
            }
            page_count = 0
            has_more = True

            while has_more:
                page_count += 1
                logger.info(f"正在处理第{page_count}页...")

                page_data, _ = get_page_data(driver, 0)

                if page_data:
                    year_data["data"].extend(page_data)
                    logger.info(f"累计已收集 {len(year_data['data'])} 条数据")

                has_more = click_next_page(driver, WebDriverWait(driver, 15))

                if page_count >= 50:
                    logger.warning("达到页数限制，终止爬取")
                    break

            if year_data["data"]:
                # 重新生成连续排名
                for i, item in enumerate(year_data["data"], 1):
                    item["排名"] = i

                all_years_data.append(year_data)
                # 每次成功爬取一个年份后立即保存
                save_data(all_years_data)

    finally:
        driver.quit()
        # 最终保存
        save_data(all_years_data)
        logger.info("\n最终数据统计:")
        logger.info(f"共爬取 {len(all_years_data)} 个年份的数据")
        if all_years_data:
            logger.info(f"最近一年数据量: {len(all_years_data[0]['data'])}")
            logger.info(f"示例数据: {all_years_data[0]['data'][0]}")


if __name__ == "__main__":
    main()