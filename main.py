import os
import aiohttp
from typing import Optional, List
from pathlib import Path
from urllib.parse import urlparse

from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.api import logger
from astrbot.api.message_components import Plain, Image

try:
    from xhamster_api import Client
except ImportError:
    logger.error("请先安装 xhamster_api: pip install xhamster_api")
    raise


@register("xhamster", "vmoranv", "XHamster 视频搜索和信息查询插件", "1.0.0")
class XHamsterPlugin(Star):
    def __init__(self, context: Context, config: dict | None = None):
        super().__init__(context, config)
        self.client: Optional[Client] = None
        self.cache_dir = Path("cache/xhamster")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._last_cache_files: List[str] = []
    
    def _get_config(self, key: str, default=None):
        """获取配置值"""
        try:
            cfg = self.context.get_config()
            if cfg:
                return cfg.get(key, default)
        except Exception as e:
            logger.warning(f"获取配置失败: {e}")
        return default

    async def initialize(self):
        """初始化插件"""
        try:
            self.client = Client()
            logger.info("XHamster 插件初始化成功")
        except Exception as e:
            logger.error(f"XHamster 插件初始化失败: {e}")

    def _cleanup_cache(self):
        """清理上一次的缓存文件"""
        for file_path in self._last_cache_files:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
                    logger.debug(f"已清理缓存文件: {file_path}")
            except Exception as e:
                logger.warning(f"清理缓存文件失败 {file_path}: {e}")
        self._last_cache_files.clear()

    async def _download_image(self, url: str) -> str:
        """下载图片到缓存目录"""
        try:
            self._cleanup_cache()
            
            parsed = urlparse(url)
            filename = os.path.basename(parsed.path) or "image.jpg"
            cache_path = self.cache_dir / filename
            
            proxy = self._get_config("proxy") if self._get_config("proxy") else None
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, proxy=proxy) as response:
                    if response.status == 200:
                        content = await response.read()
                        with open(cache_path, 'wb') as f:
                            f.write(content)
                        self._last_cache_files.append(str(cache_path))
                        return str(cache_path)
        except Exception as e:
            logger.error(f"下载图片失败: {e}")
        return ""

    async def _blur_image(self, image_path: str, blur_level: int) -> str:
        """对图片进行打码处理"""
        try:
            from PIL import Image as PILImage, ImageFilter
            
            logger.info(f"开始打码处理: {image_path}, blur_level={blur_level}")
            img = PILImage.open(image_path)
            # 增加打码程度，使用更大的 radius
            radius = max(blur_level / 2, 30)  # 最小半径为30，blur_level=100时radius=50
            logger.info(f"使用模糊半径: {radius}")
            blurred = img.filter(ImageFilter.GaussianBlur(radius=radius))
            
            blurred_path = image_path.replace(".", "_blurred.")
            blurred.save(blurred_path)
            
            self._last_cache_files.append(blurred_path)
            logger.info(f"打码完成: {blurred_path}")
            return blurred_path
        except ImportError:
            logger.warning("未安装 Pillow，跳过打码处理")
            return image_path
        except Exception as e:
            logger.error(f"打码处理失败: {e}")
            return image_path

    def _format_number(self, num_str: str) -> str:
        """格式化数字显示"""
        return num_str.strip()

    @filter.command("xh_search")
    async def search_videos(self, event: AstrMessageEvent, *args):
        """搜索视频 - 用法: /xh_search 关键词 [页数]"""
        if not args:
            yield event.plain_result("用法: /xh_search 关键词 [页数]\u200E")
            return
        
        query = " ".join(args[:-1]) if len(args) > 1 else args[0]
        pages = int(args[-1]) if args[-1].isdigit() else self._get_config("max_pages", 2)
        
        try:
            yield event.plain_result(f"正在搜索: {query}...\u200E")
            
            videos = self.client.search_videos(
                query=query,
                pages=pages,
                videos_concurrency=self._get_config("videos_concurrency", 2),
                pages_concurrency=self._get_config("pages_concurrency", 1)
            )
            
            response = f"🔍 搜索结果: {query}\u200E\n\n"
            count = 0
            max_results = 10  # 限制显示数量
            
            for video in videos:
                if count >= max_results:
                    break
                count += 1
                response += f"{count}. {video.title}\u200E\n"
                response += f"   链接: {video.url}\u200E\n"
                if hasattr(video, 'thumbnail'):
                    response += f"   封面: {video.thumbnail}\u200E\n"
                response += "\n"
            
            if count == 0:
                response += "未找到相关视频\u200E"
            else:
                response += f"共显示 {count} 个结果（最多 {max_results} 个）\u200E"
            
            yield event.plain_result(response)
            
        except Exception as e:
            logger.error(f"搜索视频失败: {e}")
            yield event.plain_result(f"搜索失败: {str(e)}\u200E")

    @filter.command("xh_video")
    async def get_video_info(self, event: AstrMessageEvent, video_id: str = ""):
        """获取视频信息 - 用法: /xh_video 视频ID"""
        if not video_id:
            args = event.message_str.split()
            if len(args) < 2:
                yield event.plain_result("用法: /xh_video 视频ID\u200E")
                return
            video_id = args[1]
        
        url = f"https://xhamster.com/videos/{video_id}"
        
        try:
            yield event.plain_result("正在获取视频信息...\u200E")
            
            video = self.client.get_video(url)
            
            response = "📹 视频信息\u200E\n\n"
            response += f"标题: {video.title}\u200E\n"
            response += f"链接: {url}\u200E\n"
            
            # 尝试获取其他属性
            if hasattr(video, 'likes'):
                response += f"点赞: {video.likes}\u200E\n"
            if hasattr(video, 'views'):
                response += f"观看: {video.views}\u200E\n"
            if hasattr(video, 'duration'):
                response += f"时长: {video.duration}\u200E\n"
            
            # 尝试获取封面
            if hasattr(video, 'thumbnail'):
                cache_path = await self._download_image(video.thumbnail)
                if cache_path:
                    blur_level = self._get_config("blur_level", 50)
                    blurred_path = await self._blur_image(cache_path, blur_level)
                    
                    chain = [
                        Plain(response),
                        Image.fromFileSystem(blurred_path)
                    ]
                    yield event.chain_result(chain)
                    return
            
            yield event.plain_result(response)
            
        except Exception as e:
            logger.error(f"获取视频信息失败: {e}")
            yield event.plain_result(f"获取失败: {str(e)}\u200E")

    @filter.command("xh_channel")
    async def get_channel_info(self, event: AstrMessageEvent, *args):
        """获取频道信息 - 用法: /xh_channel 频道ID"""
        if not args:
            yield event.plain_result("用法: /xh_channel 频道ID\u200E")
            return
        
        channel_id = args[0]
        url = f"https://xhamster.com/channels/{channel_id}"
        
        try:
            yield event.plain_result("正在获取频道信息...\u200E")
            
            channel = self.client.get_channel(url)
            
            response = "📺 频道信息\u200E\n\n"
            response += f"名称: {channel.name}\u200E\n"
            response += f"订阅数: {channel.subscribers_count}\u200E\n"
            response += f"视频数: {channel.videos_count}\u200E\n"
            response += f"总观看: {channel.total_views_count}\u200E\n"
            response += f"链接: {url}\u200E\n"
            
            # 获取详细信息
            info = channel.get_information()
            if info:
                response += "\n详细信息:\u200E\n"
                for key, value in info.items():
                    response += f"{key}: {value}\u200E\n"
            
            # 尝试获取头像
            if hasattr(channel, 'avatar_url'):
                cache_path = await self._download_image(channel.avatar_url)
                if cache_path:
                    blur_level = self._get_config("blur_level", 50)
                    blurred_path = await self._blur_image(cache_path, blur_level)
                    
                    chain = [
                        Plain(response),
                        Image.fromFileSystem(blurred_path)
                    ]
                    yield event.chain_result(chain)
                    return
            
            yield event.plain_result(response)
            
        except Exception as e:
            logger.error(f"获取频道信息失败: {e}")
            yield event.plain_result(f"获取失败: {str(e)}\u200E")

    @filter.command("xh_creator")
    async def get_creator_info(self, event: AstrMessageEvent, *args):
        """获取创作者信息 - 用法: /xh_creator 创作者ID"""
        if not args:
            yield event.plain_result("用法: /xh_creator 创作者ID\u200E")
            return
        
        creator_id = args[0]
        url = f"https://xhamster.com/creators/{creator_id}"
        
        try:
            yield event.plain_result("正在获取创作者信息...\u200E")
            
            creator = self.client.get_creator(url)
            
            response = "👤 创作者信息\u200E\n\n"
            response += f"名称: {creator.name}\u200E\n"
            response += f"订阅数: {creator.subscribers_count}\u200E\n"
            response += f"视频数: {creator.videos_count}\u200E\n"
            response += f"总观看: {creator.total_views_count}\u200E\n"
            response += f"链接: {url}\u200E\n"
            
            # 获取详细信息
            info = creator.get_information()
            if info:
                response += "\n详细信息:\u200E\n"
                for key, value in info.items():
                    response += f"{key}: {value}\u200E\n"
            
            # 尝试获取头像
            if hasattr(creator, 'avatar_url'):
                cache_path = await self._download_image(creator.avatar_url)
                if cache_path:
                    blur_level = self._get_config("blur_level", 50)
                    blurred_path = await self._blur_image(cache_path, blur_level)
                    
                    chain = [
                        Plain(response),
                        Image.fromFileSystem(blurred_path)
                    ]
                    yield event.chain_result(chain)
                    return
            
            yield event.plain_result(response)
            
        except Exception as e:
            logger.error(f"获取创作者信息失败: {e}")
            yield event.plain_result(f"获取失败: {str(e)}\u200E")

    @filter.command("xh_pornstar")
    async def get_pornstar_info(self, event: AstrMessageEvent, *args):
        """获取色情明星信息 - 用法: /xh_pornstar 明星ID"""
        if not args:
            yield event.plain_result("用法: /xh_pornstar 明星ID\u200E")
            return
        
        pornstar_id = args[0]
        url = f"https://xhamster.com/pornstars/{pornstar_id}"
        
        try:
            yield event.plain_result("正在获取明星信息...\u200E")
            
            pornstar = self.client.get_pornstar(url)
            
            response = "⭐ 明星信息\u200E\n\n"
            response += f"名称: {pornstar.name}\u200E\n"
            response += f"订阅数: {pornstar.subscribers_count}\u200E\n"
            response += f"视频数: {pornstar.videos_count}\u200E\n"
            response += f"总观看: {pornstar.total_views_count}\u200E\n"
            response += f"链接: {url}\u200E\n"
            
            # 获取详细信息
            info = pornstar.get_information()
            if info:
                response += "\n详细信息:\u200E\n"
                for key, value in info.items():
                    response += f"{key}: {value}\u200E\n"
            
            # 尝试获取头像
            if hasattr(pornstar, 'avatar_url'):
                cache_path = await self._download_image(pornstar.avatar_url)
                if cache_path:
                    blur_level = self._get_config("blur_level", 50)
                    blurred_path = await self._blur_image(cache_path, blur_level)
                    
                    chain = [
                        Plain(response),
                        Image.fromFileSystem(blurred_path)
                    ]
                    yield event.chain_result(chain)
                    return
            
            yield event.plain_result(response)
            
        except Exception as e:
            logger.error(f"获取明星信息失败: {e}")
            yield event.plain_result(f"获取失败: {str(e)}\u200E")

    @filter.command("xh_short")
    async def get_short_info(self, event: AstrMessageEvent, *args):
        """获取短视频信息 - 用法: /xh_short 短视频ID"""
        if not args:
            yield event.plain_result("用法: /xh_short 短视频ID\u200E")
            return
        
        short_id = args[0]
        url = f"https://xhamster.com/videos/{short_id}"
        
        try:
            yield event.plain_result("正在获取短视频信息...\u200E")
            
            # 短视频也是视频，使用相同的 API
            video = self.client.get_video(url)
            
            response = "🎬 短视频信息\u200E\n\n"
            response += f"标题: {video.title}\u200E\n"
            response += f"链接: {url}\u200E\n"
            
            if hasattr(video, 'likes'):
                response += f"点赞: {video.likes}\u200E\n"
            
            yield event.plain_result(response)
            
        except Exception as e:
            logger.error(f"获取短视频信息失败: {e}")
            yield event.plain_result(f"获取失败: {str(e)}\u200E")

    @filter.command("xh_channel_videos")
    async def get_channel_videos(self, event: AstrMessageEvent, *args):
        """获取频道视频列表 - 用法: /xh_channel_videos 频道ID [页数]"""
        if not args:
            yield event.plain_result("用法: /xh_channel_videos 频道ID [页数]\u200E")
            return
        
        channel_id = args[0]
        pages = int(args[1]) if len(args) > 1 and args[1].isdigit() else self._get_config("max_pages", 2)
        url = f"https://xhamster.com/channels/{channel_id}"
        
        try:
            yield event.plain_result("正在获取频道视频列表...\u200E")
            
            channel = self.client.get_channel(url)
            videos = channel.videos(
                pages=pages,
                videos_concurrency=self._get_config("videos_concurrency", 2),
                pages_concurrency=self._get_config("pages_concurrency", 1)
            )
            
            response = f"📺 频道视频列表: {channel.name}\u200E\n\n"
            count = 0
            max_results = 10
            
            for video in videos:
                if count >= max_results:
                    break
                count += 1
                response += f"{count}. {video.title}\u200E\n"
                response += f"   链接: {video.url}\u200E\n\n"
            
            if count == 0:
                response += "该频道暂无视频\u200E"
            else:
                response += f"共显示 {count} 个视频（最多 {max_results} 个）\u200E"
            
            yield event.plain_result(response)
            
        except Exception as e:
            logger.error(f"获取频道视频失败: {e}")
            yield event.plain_result(f"获取失败: {str(e)}\u200E")

    @filter.command("xh_creator_videos")
    async def get_creator_videos(self, event: AstrMessageEvent, *args):
        """获取创作者视频列表 - 用法: /xh_creator_videos 创作者ID [页数]"""
        if not args:
            yield event.plain_result("用法: /xh_creator_videos 创作者ID [页数]\u200E")
            return
        
        creator_id = args[0]
        pages = int(args[1]) if len(args) > 1 and args[1].isdigit() else self._get_config("max_pages", 2)
        url = f"https://xhamster.com/creators/{creator_id}"
        
        try:
            yield event.plain_result("正在获取创作者视频列表...\u200E")
            
            creator = self.client.get_creator(url)
            videos = creator.videos(
                pages=pages,
                videos_concurrency=self._get_config("videos_concurrency", 2),
                pages_concurrency=self._get_config("pages_concurrency", 1)
            )
            
            response = f"👤 创作者视频列表: {creator.name}\u200E\n\n"
            count = 0
            max_results = 10
            
            for video in videos:
                if count >= max_results:
                    break
                count += 1
                response += f"{count}. {video.title}\u200E\n"
                response += f"   链接: {video.url}\u200E\n\n"
            
            if count == 0:
                response += "该创作者暂无视频\u200E"
            else:
                response += f"共显示 {count} 个视频（最多 {max_results} 个）\u200E"
            
            yield event.plain_result(response)
            
        except Exception as e:
            logger.error(f"获取创作者视频失败: {e}")
            yield event.plain_result(f"获取失败: {str(e)}\u200E")

    @filter.command("xh_pornstar_videos")
    async def get_pornstar_videos(self, event: AstrMessageEvent, *args):
        """获取明星视频列表 - 用法: /xh_pornstar_videos 明星ID [页数]"""
        if not args:
            yield event.plain_result("用法: /xh_pornstar_videos 明星ID [页数]\u200E")
            return
        
        pornstar_id = args[0]
        pages = int(args[1]) if len(args) > 1 and args[1].isdigit() else self._get_config("max_pages", 2)
        url = f"https://xhamster.com/pornstars/{pornstar_id}"
        
        try:
            yield event.plain_result("正在获取明星视频列表...\u200E")
            
            pornstar = self.client.get_pornstar(url)
            videos = pornstar.videos(
                pages=pages,
                videos_concurrency=self._get_config("videos_concurrency", 2),
                pages_concurrency=self._get_config("pages_concurrency", 1)
            )
            
            response = f"⭐ 明星视频列表: {pornstar.name}\u200E\n\n"
            count = 0
            max_results = 10
            
            for video in videos:
                if count >= max_results:
                    break
                count += 1
                response += f"{count}. {video.title}\u200E\n"
                response += f"   链接: {video.url}\u200E\n\n"
            
            if count == 0:
                response += "该明星暂无视频\u200E"
            else:
                response += f"共显示 {count} 个视频（最多 {max_results} 个）\u200E"
            
            yield event.plain_result(response)
            
        except Exception as e:
            logger.error(f"获取明星视频失败: {e}")
            yield event.plain_result(f"获取失败: {str(e)}\u200E")

    @filter.command("xh_shorts")
    async def get_shorts(self, event: AstrMessageEvent, *args):
        """获取频道短视频列表 - 用法: /xh_shorts 频道ID [页数]"""
        if not args:
            yield event.plain_result("用法: /xh_shorts 频道ID [页数]\u200E")
            return
        
        channel_id = args[0]
        pages = int(args[1]) if len(args) > 1 and args[1].isdigit() else self._get_config("max_pages", 2)
        url = f"https://xhamster.com/channels/{channel_id}"
        
        try:
            yield event.plain_result("正在获取短视频列表...\u200E")
            
            channel = self.client.get_channel(url)
            shorts = channel.get_shorts(
                pages=pages,
                videos_concurrency=self._get_config("videos_concurrency", 2),
                pages_concurrency=self._get_config("pages_concurrency", 1)
            )
            
            response = f"🎬 短视频列表: {channel.name}\u200E\n\n"
            count = 0
            max_results = 10
            
            for short in shorts:
                if count >= max_results:
                    break
                count += 1
                response += f"{count}. {short.title}\u200E\n"
                response += f"   链接: {short.url}\u200E\n"
                if hasattr(short, 'likes'):
                    response += f"   点赞: {short.likes}\u200E\n"
                response += "\n"
            
            if count == 0:
                response += "该频道暂无短视频\u200E"
            else:
                response += f"共显示 {count} 个短视频（最多 {max_results} 个）\u200E"
            
            yield event.plain_result(response)
            
        except Exception as e:
            logger.error(f"获取短视频失败: {e}")
            yield event.plain_result(f"获取失败: {str(e)}\u200E")

    async def terminate(self):
        """插件销毁时清理资源"""
        self._cleanup_cache()
        logger.info("XHamster 插件已卸载")
