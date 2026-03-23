import os
import time
import random
import getpass
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

from instagrapi import Client
from instagrapi.mixins.challenge import ChallengeChoice
from instagrapi.exceptions import (
    ChallengeRequired,
    LoginRequired,
    TwoFactorRequired,
    ChallengeRedirection,
    CheckpointRequired,
    FeedbackRequired,
    PleaseWaitFewMinutes,
    PrivateAccount,
    AccountSuspended,
    UnknownError
)

class InstagramProfileChanger:
    def __init__(self, session_file: str = "instagram_session.json"):
        self.client = Client()
        self.session_file = session_file
        self.username = None
        self.password = None
        self.logger = self._setup_logger()
        
        # Initialize session
        self._load_session()
        
    def _setup_logger(self) -> logging.Logger:
        """Setup logging configuration"""
        logger = logging.getLogger('InstagramProfileChanger')
        logger.setLevel(logging.INFO)
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            
        return logger
    
    def _load_session(self):
        """Load existing session if available"""
        if os.path.exists(self.session_file):
            try:
                self.client.load_settings(self.session_file)
                self.logger.info("Session loaded from file")
            except Exception as e:
                self.logger.warning(f"Failed to load session: {e}")
    
    def _save_session(self):
        """Save current session to file"""
        try:
            self.client.dump_settings(self.session_file)
            self.logger.info("Session saved successfully")
        except Exception as e:
            self.logger.error(f"Failed to save session: {e}")
    
    def _get_security_code(self) -> str:
        """Get 2FA security code from user"""
        while True:
            code = getpass.getpass("Enter 2FA security code: ").strip()
            if code and code.isdigit():
                return code
            print("Invalid code. Please enter a numeric security code.")
    
    def _handle_challenge(self, challenge: Dict[str, Any]) -> bool:
        """Handle various Instagram challenges"""
        try:
            choice = challenge.get('choice')
            
            if choice == ChallengeChoice.SMS:
                print("SMS verification required. Check your phone.")
                code = self._get_security_code()
                self.client.challenge_resolve_code(code)
                
            elif choice == ChallengeChoice.EMAIL:
                print("Email verification required. Check your email.")
                code = self._get_security_code()
                self.client.challenge_resolve_code(code)
                
            elif choice == ChallengeChoice.TOTP:
                print("Authenticator app verification required.")
                code = self._get_security_code()
                self.client.challenge_resolve_code(code)
                
            else:
                print(f"Unknown challenge type: {choice}")
                return False
                
            return True
            
        except Exception as e:
            self.logger.error(f"Challenge handling failed: {e}")
            return False
    
    def _handle_two_factor(self) -> bool:
        """Handle two-factor authentication"""
        try:
            print("\n" + "="*50)
            print("TWO-FACTOR AUTHENTICATION REQUIRED")
            print("="*50)
            print("Choose your 2FA method:")
            print("1. SMS")
            print("2. Authenticator App (TOTP)")
            print("3. Backup Code")
            
            choice = input("Enter your choice (1-3): ").strip()
            
            if choice == "1":
                print("SMS code sent to your registered phone number.")
                code = self._get_security_code()
                self.client.two_factor_login(code)
                
            elif choice == "2":
                print("Enter code from your authenticator app.")
                code = self._get_security_code()
                self.client.two_factor_login(code)
                
            elif choice == "3":
                code = getpass.getpass("Enter backup code: ").strip()
                self.client.two_factor_login(code)
                
            else:
                print("Invalid choice.")
                return False
                
            return True
            
        except Exception as e:
            self.logger.error(f"2FA handling failed: {e}")
            return False
    
    def advanced_login(self, username: str, password: str) -> bool:
        """Advanced login with comprehensive security handling"""
        self.username = username
        self.password = password
        
        try:
            print("\n" + "="*50)
            print("ATTEMPTING LOGIN...")
            print("="*50)
            
            # Try to login with session first
            try:
                self.client.login(username, password)
                self.logger.info("Login successful with session")
                self._save_session()
                return True
                
            except (ChallengeRequired, CheckpointRequired) as e:
                self.logger.info(f"Challenge required: {e}")
                
                # Handle challenge
                challenge = self.client.challenge_resolve(self.username)
                
                if not challenge:
                    print("Failed to resolve challenge")
                    return False
                
                if not self._handle_challenge(challenge):
                    return False
                
                # Retry login after challenge
                self.client.login(username, password)
                self._save_session()
                return True
                
            except TwoFactorRequired as e:
                self.logger.info("Two-factor authentication required")
                
                if not self._handle_two_factor():
                    return False
                
                self._save_session()
                return True
                
            except PleaseWaitFewMinutes as e:
                print(f"Rate limited. Please wait: {e}")
                wait_time = int(str(e).split('wait ')[1].split(' minutes')[0])
                print(f"Waiting {wait_time} minutes...")
                time.sleep(wait_time * 60)
                return self.advanced_login(username, password)
                
            except (PrivateAccount, AccountSuspended, UnknownError) as e:
                print(f"Login failed: {e}")
                return False
                
        except Exception as e:
            self.logger.error(f"Unexpected login error: {e}")
            return False
    
    def get_image_files(self, folder_path: str) -> List[str]:
        """Get all image files from folder"""
        valid_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp'}
        image_files = []
        
        try:
            folder = Path(folder_path)
            if not folder.exists():
                raise FileNotFoundError(f"Folder not found: {folder_path}")
            
            for file_path in folder.iterdir():
                if file_path.suffix.lower() in valid_extensions:
                    image_files.append(str(file_path))
                    
            return sorted(image_files)
            
        except Exception as e:
            self.logger.error(f"Error getting image files: {e}")
            return []
    
    def change_profile_picture(self, image_path: str) -> bool:
        """Change profile picture"""
        try:
            if not os.path.exists(image_path):
                raise FileNotFoundError(f"Image not found: {image_path}")
            
            print(f"Changing profile picture to: {os.path.basename(image_path)}")
            
            # Upload and set as profile picture
            self.client.account_change_profile_picture(image_path)
            
            self.logger.info(f"Profile picture changed successfully to: {image_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to change profile picture: {e}")
            return False
    
    def schedule_rotation(self, folder_path: str, interval_minutes: int = 60):
        """Schedule automatic profile picture rotation"""
        print(f"\nStarting profile picture rotation...")
        print(f"Folder: {folder_path}")
        print(f"Interval: {interval_minutes} minutes")
        print("Press Ctrl+C to stop\n")
        
        images = self.get_image_files(folder_path)
        
        if not images:
            print("No valid images found in the folder!")
            return
        
        current_index = 0
        
        try:
            while True:
                # Change to current image
                current_image = images[current_index]
                
                if self.change_profile_picture(current_image):
                    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Changed to: {os.path.basename(current_image)}")
                else:
                    print(f"Failed to change to: {os.path.basename(current_image)}")
                
                # Move to next image
                current_index = (current_index + 1) % len(images)
                
                # Wait for next change
                print(f"Next change in {interval_minutes} minutes...")
                time.sleep(interval_minutes * 60)
                
        except KeyboardInterrupt:
            print("\nProfile picture rotation stopped by user")
        except Exception as e:
            self.logger.error(f"Rotation error: {e}")
    
    def manual_change(self, folder_path: str):
        """Manual profile picture change with preview"""
        images = self.get_image_files(folder_path)
        
        if not images:
            print("No valid images found in the folder!")
            return
        
        print("\nAvailable images:")
        for i, image in enumerate(images, 1):
            print(f"{i}. {os.path.basename(image)}")
        
        while True:
            try:
                choice = input(f"\nEnter image number (1-{len(images)}) or 'q' to quit: ").strip()
                
                if choice.lower() == 'q':
                    break
                
                index = int(choice) - 1
                
                if 0 <= index < len(images):
                    selected_image = images[index]
                    
                    # Show preview info
                    file_size = os.path.getsize(selected_image) / (1024 * 1024)